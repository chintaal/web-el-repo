from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from collections import defaultdict
import os
import json
import sys
import time
from enum import Enum

# Add KnowledgeBaseParsing directory to path for importing modules
KBP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))), "KnowledgeBaseParsing")
sys.path.append(KBP_DIR)

# Import RAG utilities
from query_chunked import get_embedding, rag_query

# Import OpenAI
import openai
from dotenv import load_dotenv
import hashlib
from functools import lru_cache

# Load environment variables
load_dotenv()

# Set your API key
openai.api_key = os.environ.get("OPENAI_API_KEY")

# Simple cache for query results
query_cache = {}

# Set the correct path to the database - use the one in KnowledgeBaseParsing directory
DEFAULT_DB_PATH = os.path.join(KBP_DIR, "fast_embed_db")

router = APIRouter(prefix="/coachpilot", tags=["coachpilot"])

class ContentFormat(str, Enum):
    CHECKLIST = "checklist"
    KANBAN = "kanban"
    TIMELINE = "timeline"
    MINDMAP = "mindmap"
    ACTION_PLAN = "action_plan"
    DAILY_ROUTINE = "daily_routine"
    COMPARISON_TABLE = "comparison_table"
    SMART_GOALS = "smart_goals"

class CoachRequest(BaseModel):
    query: str = Field(..., description="The coaching query or topic to address")
    formats: List[ContentFormat] = Field(
        default=[ContentFormat.ACTION_PLAN], 
        description="The desired content formats to generate"
    )
    top_k: int = Field(default=10, description="Number of book chunks to retrieve")
    max_tokens: int = Field(default=16000, description="Maximum tokens in the response")
    include_sources: bool = Field(default=True, description="Whether to include book sources in the response")
    db_path: str = Field(default=DEFAULT_DB_PATH, description="Path to vector database")
    detailed_response: bool = Field(default=False, description="Whether to include detailed explanations in the response")

class BookSource(BaseModel):
    title: str
    relevance: float
    chunks_used: int
    key_insights: List[str]

class ContentSection(BaseModel):
    format: ContentFormat
    title: str
    content: Dict[str, Any]
    description: Optional[str] = None

class CoachResponse(BaseModel):
    query: str
    summary: str
    sections: List[ContentSection]
    sources: Optional[List[BookSource]] = None
    execution_time: float

@router.post("/generate", response_model=CoachResponse)
async def generate_coach_content(request: CoachRequest = Body(...)):
    """
    Generate structured coaching content based on a query using the book knowledge base.
    """
    start_time = time.time()
    
    try:
        # Create a cache key based on the request parameters
        cache_key = f"{request.query}_{','.join(sorted([f.value for f in request.formats]))}"
        cache_key += f"_{request.top_k}_{request.include_sources}_{request.detailed_response}"
        cache_key = hashlib.md5(cache_key.encode()).hexdigest()
        
        # Check if we have a cached response
        if cache_key in query_cache:
            print("Using cached response")
            cached_response = query_cache[cache_key]
            # Update execution time for the cached response
            cached_response.execution_time = time.time() - start_time
            return cached_response
        
        # Print the database path for debugging
        print(f"Using database path: {request.db_path}")
        
        # Check if the database exists
        if not os.path.exists(request.db_path):
            # If not, try to use the default path
            if request.db_path != DEFAULT_DB_PATH and os.path.exists(DEFAULT_DB_PATH):
                print(f"Specified database path {request.db_path} not found, using default path instead: {DEFAULT_DB_PATH}")
                request.db_path = DEFAULT_DB_PATH
            else:
                available_paths = []
                # Check if the database exists in KnowledgeBaseParsing directory
                kbp_path = os.path.join(KBP_DIR, "fast_embed_db")
                if os.path.exists(kbp_path):
                    available_paths.append(kbp_path)
                
                # Check if there's a database in the chunked_vector_db path
                chunked_path = os.path.join(KBP_DIR, "chunked_vector_db")
                if os.path.exists(chunked_path):
                    available_paths.append(chunked_path)
                
                if available_paths:
                    request.db_path = available_paths[0]
                    print(f"Using alternative database path: {request.db_path}")
                else:
                    raise ValueError(f"No vector database found at {request.db_path} or any alternative locations")
        
        # Get speed optimization parameters (if set via test-generate endpoint)
        speed_params = getattr(request, '_speed_params', {})
        use_query_expansion = speed_params.get("use_query_expansion", True)
        query_expansions = speed_params.get("query_expansions", 4)
        chunks_per_book_limit = speed_params.get("chunks_per_book", 10)
        
        # 1. Expand query for better retrieval using GPT-4o (skip for fast mode)
        all_queries = [request.query]  # Always include original query
        
        if use_query_expansion and query_expansions > 0:
            query_expansion_prompt = f"""Given the user query: "{request.query}"

Generate {query_expansions} alternative phrasings or related queries that would help find relevant content in a book knowledge base. 
Focus on synonyms, related concepts, and different ways to express the same idea.
Return only a JSON array of query strings, no other text.

Example:
Input: "How to make friends?"
Output: ["building friendships", "winning friends", "developing relationships", "making connections"]"""
            
            try:
                expansion_response = openai.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a query expansion assistant. Return only valid JSON arrays."},
                        {"role": "user", "content": query_expansion_prompt}
                    ],
                    max_tokens=150,
                    temperature=0.7
                )
                expanded_queries = json.loads(expansion_response.choices[0].message.content)
                # Add expanded queries to the list
                all_queries.extend(expanded_queries[:query_expansions])
                print(f"Query expansion successful. Using {len(all_queries)} queries: {all_queries[:3]}...")
            except Exception as e:
                print(f"Query expansion failed, using original query: {e}")
        else:
            print(f"Fast mode: Skipping query expansion, using original query only")
        
        # 2. Retrieve chunks for all query variations and merge results
        all_chunks_by_book = defaultdict(list)
        seen_chunk_ids = set()
        
        # Adjust chunks per query based on speed mode
        if not use_query_expansion:
            chunks_per_query = request.top_k * 2  # Fast mode: fewer chunks
        else:
            chunks_per_query = max(request.top_k * 2, 20)  # Normal mode: more chunks
        
        for query_variant in all_queries:
            rag_results = rag_query(
                query=query_variant,
                top_k=chunks_per_query,
                model="gpt-4o",
                db_path=request.db_path,
                embedding_model="text-embedding-3-small",
                return_raw_results=True
            )
            
            # Merge results, avoiding duplicates
            for book_title, chunks in rag_results["sources"].items():
                for chunk in chunks:
                    # Create unique ID for chunk based on content hash
                    chunk_id = hashlib.md5(f"{book_title}_{chunk['content'][:100]}".encode()).hexdigest()
                    if chunk_id not in seen_chunk_ids:
                        seen_chunk_ids.add(chunk_id)
                        all_chunks_by_book[book_title].append(chunk)
        
        # 3. Re-rank chunks by relevance and select best ones per book
        book_sources = []
        context_text = ""
        chunk_citations = {}
        chunk_counter = 0
        
        print(f"Retrieved chunks from {len(all_chunks_by_book)} books")
        for book_title, chunks in all_chunks_by_book.items():
            print(f"  - {book_title}: {len(chunks)} chunks")
            # Sort all chunks by relevance (highest first)
            sorted_chunks = sorted(chunks, key=lambda x: x["relevance"], reverse=True)
            # Use limited chunks per book based on speed mode
            limited_chunks = sorted_chunks[:chunks_per_book_limit]
            
            # Store each chunk with a unique ID for citation
            chunk_content_parts = []
            for chunk in limited_chunks:
                chunk_id = f"CHUNK_{chunk_counter}"
                chunk_citations[chunk_id] = {
                    "book_title": book_title,
                    "content": chunk["content"],
                    "relevance": chunk["relevance"],
                    "chunk_index": chunk.get("chunk_index", 0),
                    "total_chunks": chunk.get("total_chunks", 1)
                }
                chunk_content_parts.append(f"[{chunk_id}] {chunk['content']}")
                chunk_counter += 1
            
            source = {
                "title": book_title,
                "relevance": max(chunk["relevance"] for chunk in chunks),
                "chunks_used": len(limited_chunks),
                "content": "\n".join([chunk["content"] for chunk in limited_chunks])
            }
            
            # Include chunk IDs in context for citation tracking
            context_text += f"Book: {book_title}\n" + "\n".join(chunk_content_parts) + "\n\n"
            
            # Add to book sources if requested
            if request.include_sources:
                book_sources.append({
                    "title": book_title,
                    "relevance": source["relevance"],
                    "chunks_used": source["chunks_used"],
                    "key_insights": []  # Will be populated later
                })
        
        # 3. Generate structured content using GPT-4o
        sections = []
        # Get response length for prompt optimization
        response_length = getattr(request, '_response_length', 75)
        system_prompt = create_system_prompt(request.formats, request.detailed_response, request.include_sources, response_length)
        
        # 4. Make a single API call for both content and insights
        combined_prompt = f"Context from books (with citation markers [CHUNK_ID]):\n{context_text}\n\n"
        combined_prompt += f"User query: {request.query}\n\n"
        combined_prompt += f"CRITICAL: Generate EXTREMELY COMPREHENSIVE, LARGE, and DETAILED structured content in JSON format for the formats: {', '.join([f.value for f in request.formats])}.\n\n"
        combined_prompt += "IMPORTANT REQUIREMENTS:\n"
        combined_prompt += "- Generate LARGE amounts of content (20-40+ items for checklists, 20-40+ steps for action plans, 30-60+ tasks for kanban)\n"
        combined_prompt += "- Include extensive detail in every field - descriptions should be comprehensive (3-5+ sentences)\n"
        combined_prompt += "- Synthesize insights from ALL relevant book sources provided\n"
        combined_prompt += "- Make every item specific, actionable, and immediately useful\n"
        combined_prompt += "- Include sub-tasks, dependencies, resources, metrics, and success criteria wherever applicable\n"
        combined_prompt += "- Think comprehensively about all aspects, angles, and related considerations\n"
        combined_prompt += "- Quality and comprehensiveness are the top priorities - generate substantial, detailed content\n\n"
        combined_prompt += "CITATION REQUIREMENTS:\n"
        combined_prompt += "- For EACH item/step/task, include a 'citations' array with chunk IDs (e.g., ['CHUNK_0', 'CHUNK_5']) that support that content\n"
        combined_prompt += "- Citations should reference the [CHUNK_ID] markers from the context above\n"
        combined_prompt += "- Include citations for the primary book sources that informed each piece of content\n"
        combined_prompt += "- Multiple citations per item are encouraged when content synthesizes multiple sources\n\n"
        
        if request.include_sources:
            combined_prompt += f"Additionally, for each book source, extract 5-8 comprehensive key insights that are most relevant to the query.\n"
            combined_prompt += f"Include these insights in a 'book_insights' object where each key is the book title and the value is an array of detailed insight strings (2-3 sentences each).\n\n"
        
        combined_prompt += "Your response must be valid JSON. Generate the MOST COMPREHENSIVE and DETAILED content possible."
        
        # Single API call with latest GPT-4o model for maximum speed and comprehensiveness
        # Adjust temperature based on speed mode (lower = faster, more deterministic)
        temperature = 0.5 if not use_query_expansion else 0.7
        
        main_response = openai.chat.completions.create(
            model="gpt-4o",  # Latest GPT-4o model for best performance, speed, and comprehensiveness
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": combined_prompt}
            ],
            max_tokens=request.max_tokens,
            temperature=temperature,  # Lower for faster responses
            response_format={"type": "json_object"}
        )
        
        # 5. Parse the response
        structured_content = json.loads(main_response.choices[0].message.content)
        
        # Create summary
        summary = structured_content.get("summary", "No summary generated.")
        
        # Process each section and enrich with citation data
        for format_type in request.formats:
            format_key = format_type.value
            if format_key in structured_content:
                content = structured_content[format_key].get("content", {})
                
                # Enrich content items with full citation information
                enriched_content = enrich_content_with_citations(content, format_type, chunk_citations)
                
                sections.append(
                    ContentSection(
                        format=format_type,
                        title=structured_content[format_key].get("title", f"{format_key.title()} Plan"),
                        content=enriched_content,
                        description=structured_content[format_key].get("description", None)
                    )
                )
        
        # Process book insights if included
        if request.include_sources and book_sources and "book_insights" in structured_content:
            insights = structured_content["book_insights"]
            
            # Match insights to book sources
            for book_source in book_sources:
                book_title = book_source["title"]
                if book_title in insights:
                    book_source["key_insights"] = insights[book_title]
                else:
                    # Try to find a close match
                    for insight_key in insights:
                        if book_title.lower() in insight_key.lower() or insight_key.lower() in book_title.lower():
                            book_source["key_insights"] = insights[insight_key]
                            break
        
        execution_time = time.time() - start_time
        
        # 7. Construct and return the response
        response = CoachResponse(
            query=request.query,
            summary=summary,
            sections=sections,
            sources=book_sources if request.include_sources else None,
            execution_time=execution_time
        )
        
        # Cache the response
        query_cache[cache_key] = response
        
        # Limit cache size to prevent memory issues
        if len(query_cache) > 100:  # Limit cache to 100 entries
            # Remove the oldest entry
            oldest_key = next(iter(query_cache))
            del query_cache[oldest_key]
            
        return response
    
    except Exception as e:
        print(f"Error in generate_coach_content: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating coach content: {str(e)}")

def create_system_prompt(formats, detailed_response, include_sources, response_length=75):
    """Create a system prompt based on requested formats and response length"""
    
    # Adjust comprehensiveness based on response length
    if response_length <= 25:  # Quick mode
        comprehensiveness_instruction = """CRITICAL: Generate CONCISE, ESSENTIAL content:
- Focus on key points only (5-10 items for checklists, 8-12 steps for action plans, 3-4 columns for kanban)
- Be brief but actionable
- Prioritize speed and clarity over detail"""
        item_counts = "5-10 items for checklists, 8-12 steps for action plans, 3-4 columns for kanban"
    elif response_length <= 50:  # Brief mode
        comprehensiveness_instruction = """CRITICAL: Generate FOCUSED, KEY content:
- Include important details (10-20 items for checklists, 12-20 steps for action plans, 4-5 columns for kanban)
- Balance detail with speed
- Focus on most actionable insights"""
        item_counts = "10-20 items for checklists, 12-20 steps for action plans, 4-5 columns for kanban"
    elif response_length <= 75:  # Detailed mode
        comprehensiveness_instruction = """CRITICAL: Generate DETAILED, COMPREHENSIVE content:
- Include substantial detail (15-30 items for checklists, 20-35 steps for action plans, 5-7 columns for kanban)
- Provide multiple layers of detail and actionable steps
- Synthesize insights from multiple sources"""
        item_counts = "15-30 items for checklists, 20-35 steps for action plans, 5-7 columns for kanban"
    else:  # Comprehensive mode
        comprehensiveness_instruction = """CRITICAL: Generate EXTREMELY COMPREHENSIVE, highly detailed content:
- Generate LARGE, DETAILED responses with extensive depth and breadth
- Include multiple layers of detail, sub-tasks, considerations, and actionable steps
- Draw from ALL relevant book knowledge provided - synthesize insights from multiple sources
- Ensure each format contains SUBSTANTIAL content (20-40+ items for checklists, 25-40+ steps for action plans, 5-8+ columns for kanban)"""
        item_counts = "20-40+ items for checklists, 25-40+ steps for action plans, 5-8+ columns for kanban"
    
    base_prompt = f"""You are CoachPilot, an advanced AI coaching assistant with deep knowledge from books on personal development, psychology, business, and more.
    
Your task is to generate {('CONCISE' if response_length <= 25 else 'DETAILED' if response_length <= 75 else 'EXTREMELY COMPREHENSIVE')}, actionable content based on the knowledge in the provided book excerpts.
The content should be directly usable for frontend visualizations like checklists, kanban boards, timelines, etc.

{comprehensiveness_instruction}
- Create content that is immediately actionable and practical
- Include specific examples, techniques, and methodologies from the books
- Ensure each format contains appropriate content ({item_counts})

Your response MUST be a valid JSON object with the following structure:
{{
  "summary": "A {'brief' if response_length <= 25 else 'detailed' if response_length <= 75 else 'comprehensive, detailed'} summary of your advice and approach ({'1-2' if response_length <= 25 else '2-4' if response_length <= 75 else '3-5'} sentences minimum)",
}}

For each requested format, include a section with that format name, containing:
- "title": A concise, engaging title for this section
- "description": A {'brief' if response_length <= 25 else 'detailed'} explanation of this content ({'1' if response_length <= 25 else '2-3'} sentences minimum)
- "content": The structured content in a format suitable for the requested visualization

"""

    # Add specific instructions for each format
    format_instructions = {
        ContentFormat.CHECKLIST: """For CHECKLIST format, generate a COMPREHENSIVE checklist with 20-40+ items:
"content": {
  "items": [
    {
      "id": "1", 
      "text": "Detailed, specific item description (be very specific and actionable)", 
      "details": "Comprehensive additional details including why this matters, how to do it, what to expect, potential challenges, and tips for success (3-5 sentences minimum)", 
      "priority": "high/medium/low",
      "category": "Optional category grouping (e.g., 'Foundation', 'Implementation', 'Optimization')",
      "estimatedTime": "Estimated time to complete (e.g., '30 minutes', '2 hours', '1 week')",
      "dependencies": ["List of other item IDs this depends on"],
      "resources": ["Specific resources, tools, or materials needed"],
      "citations": ["CHUNK_0", "CHUNK_5"]  // REQUIRED: Array of chunk IDs from context that support this item
    },
    ...
  ]
}
GENERATE 20-40+ COMPREHENSIVE CHECKLIST ITEMS covering all aspects of the topic. Include citations for each item.""",
        
        ContentFormat.KANBAN: """For KANBAN format, create a COMPREHENSIVE kanban board with 5-8+ columns and 30-60+ total items:
"content": {
  "columns": [
    {
      "id": "backlog", 
      "title": "Backlog / Ideas", 
      "items": [
        {
          "id": "1", 
          "text": "Detailed task description (be very specific)", 
          "details": "Comprehensive details including context, requirements, expected outcomes, and success criteria (3-5 sentences minimum)",
          "priority": "high/medium/low",
          "estimatedEffort": "Estimated effort (e.g., 'Low', 'Medium', 'High', or specific time)",
          "tags": ["tag1", "tag2"],
          "assignee": "Who should handle this (optional)",
          "dueDate": "Suggested timeline (optional)",
          "citations": ["CHUNK_0", "CHUNK_5"]  // REQUIRED: Array of chunk IDs from context that support this task
        },
        ...
      ]
    },
    {
      "id": "planning", 
      "title": "Planning / Ready to Start", 
      "items": [...]
    },
    {
      "id": "todo", 
      "title": "To Do / Ready", 
      "items": [...]
    },
    {
      "id": "doing", 
      "title": "In Progress / Active", 
      "items": [...]
    },
    {
      "id": "review", 
      "title": "Review / Quality Check", 
      "items": [...]
    },
    {
      "id": "blocked", 
      "title": "Blocked / Needs Help", 
      "items": [...]
    },
    {
      "id": "done", 
      "title": "Done / Completed", 
      "items": [...]
    }
  ]
}
GENERATE 5-8+ COLUMNS with 30-60+ TOTAL TASKS distributed across columns. Make it comprehensive and actionable.""",
        
        ContentFormat.TIMELINE: """For TIMELINE format, use:
"content": {
  "timeUnits": "days/weeks/months",
  "events": [
    {"id": "1", "title": "Event title", "description": "Event description", "time": "Time marker", "duration": "Duration if applicable"},
    ...
  ]
}""",
        
        ContentFormat.MINDMAP: """For MINDMAP format, use:
"content": {
  "central": "Main concept",
  "branches": [
    {
      "id": "1",
      "text": "Branch concept",
      "children": [
        {"id": "1-1", "text": "Sub-concept"},
        {"id": "1-2", "text": "Sub-concept", "children": [...]}
      ]
    },
    ...
  ]
}""",
        
        ContentFormat.ACTION_PLAN: """For ACTION_PLAN format, create a COMPREHENSIVE action plan with 20-40+ detailed steps:
"content": {
  "goal": "Main goal (detailed, specific, and measurable - 2-3 sentences)",
  "overview": "Comprehensive overview of the approach and strategy (4-6 sentences)",
  "timeline": "Overall timeline estimate (e.g., '3 months', '6 weeks')",
  "steps": [
    {
      "id": "1", 
      "action": "Detailed, specific step description (be very actionable and clear - 2-3 sentences)", 
      "timeframe": "Expected timeframe (be specific: e.g., 'Week 1-2', 'Days 1-5', 'Month 1')", 
      "resources": ["Specific Resource 1 with description", "Specific Resource 2 with description", "Include tools, materials, people, knowledge sources"],
      "metrics": ["Specific, measurable metric 1", "Specific, measurable metric 2", "Include KPIs, success indicators, and validation criteria"],
      "subSteps": ["Sub-step 1", "Sub-step 2", "Sub-step 3", "Break down into 3-7 actionable sub-steps"],
      "dependencies": ["List of step IDs this depends on"],
      "potentialChallenges": ["Challenge 1 with mitigation", "Challenge 2 with mitigation"],
      "successCriteria": "What success looks like for this step (2-3 sentences)",
      "priority": "high/medium/low",
      "estimatedEffort": "Estimated effort (hours/days/weeks)",
      "citations": ["CHUNK_0", "CHUNK_5"]  // REQUIRED: Array of chunk IDs from context that support this step
    },
    ...
  ],
  "milestones": [
    {"id": "m1", "title": "Milestone title", "description": "What this milestone represents", "targetDate": "When to achieve this", "steps": ["Step IDs that contribute"]}
  ],
  "risks": [
    {"risk": "Risk description", "impact": "High/Medium/Low", "mitigation": "How to mitigate", "contingency": "Backup plan"}
  ]
}
GENERATE 20-40+ COMPREHENSIVE ACTION STEPS with extensive detail in each step.""",
        
        ContentFormat.DAILY_ROUTINE: """For DAILY_ROUTINE format, use:
"content": {
  "timeBlocks": [
    {"id": "1", "timeRange": "6:00-7:00 AM", "activity": "Activity description", "purpose": "Why this matters", "priority": 1-5},
    ...
  ]
}""",
        
        ContentFormat.COMPARISON_TABLE: """For COMPARISON_TABLE format, use:
"content": {
  "headers": ["Aspect", "Option 1", "Option 2", ...],
  "rows": [
    {"id": "1", "cells": ["Feature 1", "Value 1A", "Value 1B", ...]},
    ...
  ]
}""",
        
        ContentFormat.SMART_GOALS: """For SMART_GOALS format, use:
"content": {
  "goals": [
    {
      "id": "1",
      "goal": "Goal statement",
      "specific": "What exactly will be accomplished",
      "measurable": "How progress will be measured",
      "achievable": "Why this is attainable",
      "relevant": "Why this matters",
      "timeBound": "Deadline or timeframe"
    },
    ...
  ]
}"""
    }
    
    # Add instructions for requested formats
    for format_type in formats:
        if format_type in format_instructions:
            base_prompt += "\n\n" + format_instructions[format_type]
    
    # Add more detail for comprehensive responses
    if detailed_response:
        base_prompt += """

CRITICAL: Generate EXTREMELY COMPREHENSIVE responses with maximum detail:
- Include extensive explanations, rationale, and context for every component
- Draw connections between different concepts from the books
- Provide specific examples, case studies, and real-world applications
- Include multiple layers of detail: high-level strategy, mid-level tactics, and granular actions
- Synthesize insights from ALL relevant book sources provided
- Make every item actionable with clear "how-to" guidance
- Include potential pitfalls, common mistakes, and how to avoid them
- Add success metrics, validation criteria, and progress indicators
- Ensure responses are large, detailed, and immediately useful
"""
    else:
        base_prompt += """

CRITICAL: Even without detailed_response flag, generate COMPREHENSIVE, LARGE responses:
- Prioritize actionable content with substantial detail
- Include enough context and explanation for each item to be immediately useful
- Generate LARGE amounts of content (20-40+ items for checklists, 20-40+ steps for action plans, 30-60+ tasks for kanban)
- Make every element specific, actionable, and well-explained
- Ensure all response elements are structured for easy rendering in a frontend application
- Quality over brevity - comprehensive and large is the goal
"""
    
    if include_sources:
        base_prompt += """

Additionally, for each book source, extract 3-5 key insights that are most relevant to the query.
Include these insights in a 'book_insights' object where each key is the book title and the value is an array of insight strings.
"""
    
    base_prompt += """

CRITICAL FINAL INSTRUCTIONS:
1. Generate LARGE, COMPREHENSIVE responses - aim for maximum depth and breadth
2. Ensure your entire response is a valid JSON object. Do not include any text outside the JSON structure.
3. Base all your recommendations directly on the book knowledge provided, synthesizing insights from multiple sources
4. Make every item specific, actionable, detailed, and immediately useful
5. Include extensive detail in descriptions, details fields, and all content elements
6. Generate SUBSTANTIAL amounts of content - this is a priority for comprehensiveness
7. Think comprehensively: consider all angles, edge cases, dependencies, and related aspects
8. Quality and comprehensiveness are more important than brevity

Remember: The goal is to create the MOST COMPREHENSIVE, DETAILED, and ACTIONABLE content possible based on the provided knowledge.
"""
    
    return base_prompt

def enrich_content_with_citations(content, format_type, chunk_citations):
    """Enrich content items with full citation information"""
    if format_type == ContentFormat.ACTION_PLAN:
        if "steps" in content:
            for step in content["steps"]:
                if "citations" in step:
                    step["citationDetails"] = [
                        {
                            "book_title": chunk_citations.get(cid, {}).get("book_title", "Unknown"),
                            "excerpt": chunk_citations.get(cid, {}).get("content", ""),
                            "relevance": chunk_citations.get(cid, {}).get("relevance", 0),
                            "chunk_index": chunk_citations.get(cid, {}).get("chunk_index", 0)
                        }
                        for cid in step["citations"]
                        if cid in chunk_citations
                    ]
    elif format_type == ContentFormat.CHECKLIST:
        if "items" in content:
            for item in content["items"]:
                if "citations" in item:
                    item["citationDetails"] = [
                        {
                            "book_title": chunk_citations.get(cid, {}).get("book_title", "Unknown"),
                            "excerpt": chunk_citations.get(cid, {}).get("content", ""),
                            "relevance": chunk_citations.get(cid, {}).get("relevance", 0),
                            "chunk_index": chunk_citations.get(cid, {}).get("chunk_index", 0)
                        }
                        for cid in item["citations"]
                        if cid in chunk_citations
                    ]
    elif format_type == ContentFormat.KANBAN:
        if "columns" in content:
            for column in content["columns"]:
                if "items" in column:
                    for item in column["items"]:
                        if "citations" in item:
                            item["citationDetails"] = [
                                {
                                    "book_title": chunk_citations.get(cid, {}).get("book_title", "Unknown"),
                                    "excerpt": chunk_citations.get(cid, {}).get("content", ""),
                                    "relevance": chunk_citations.get(cid, {}).get("relevance", 0),
                                    "chunk_index": chunk_citations.get(cid, {}).get("chunk_index", 0)
                                }
                                for cid in item["citations"]
                                if cid in chunk_citations
                            ]
    
    return content

# Add a simple GET endpoint for testing
@router.get("/test")
async def test_coachpilot():
    """Test endpoint to verify the CoachPilot API is running"""
    return {"status": "ok", "message": "CoachPilot API is running"}

# Add a simple POST endpoint for Postman testing
@router.post("/test-generate")
async def test_generate(request: dict = Body(...)):
    """
    Simple endpoint for testing CoachPilot with Postman
    Example request body:
    {
        "query": "How can I improve my time management?",
        "format": "action_plan",  # optional
        "response_length": 75  # 0-100, controls speed vs comprehensiveness
    }
    """
    start_time = time.time()
    
    try:
        # Extract query from request
        query = request.get("query")
        if not query:
            raise HTTPException(status_code=400, detail="Query parameter is required")
        
        # Set default format if not provided
        format_str = request.get("format", "action_plan")
        try:
            format_enum = ContentFormat(format_str)
        except ValueError:
            # Default to action plan if invalid format
            format_enum = ContentFormat.ACTION_PLAN
        
        # Get response length (0-100, default 75)
        response_length = request.get("response_length", 75)
        response_length = max(0, min(100, int(response_length)))  # Clamp to 0-100
        
        # Calculate parameters based on response length for speed optimization
        # Lower response_length = faster, less comprehensive
        # Higher response_length = slower, more comprehensive
        
        if response_length <= 25:  # Quick mode
            top_k = 3
            max_tokens = 2000
            chunks_per_book = 3
            use_query_expansion = False
            query_expansions = 0
        elif response_length <= 50:  # Brief mode
            top_k = 5
            max_tokens = 4000
            chunks_per_book = 5
            use_query_expansion = True
            query_expansions = 2
        elif response_length <= 75:  # Detailed mode
            top_k = 8
            max_tokens = 8000
            chunks_per_book = 8
            use_query_expansion = True
            query_expansions = 3
        else:  # Comprehensive mode (75-100)
            top_k = 10
            max_tokens = 16000
            chunks_per_book = 10
            use_query_expansion = True
            query_expansions = 4
        
        # Create a simplified coach request
        coach_request = CoachRequest(
            query=query,
            formats=[format_enum],
            top_k=top_k,
            max_tokens=max_tokens,
            include_sources=True,
            db_path=DEFAULT_DB_PATH,
            detailed_response=response_length > 50  # Only detailed for > 50
        )
        
        # Store optimization parameters for use in generate_coach_content
        coach_request._speed_params = {
            "chunks_per_book": chunks_per_book,
            "use_query_expansion": use_query_expansion,
            "query_expansions": query_expansions
        }
        
        # Store response length for use in generate_coach_content
        coach_request._response_length = response_length
        
        # Use the existing generate_coach_content logic
        result = await generate_coach_content(coach_request)
        
        # Calculate processing time
        processing_time = time.time() - start_time
        
        # Return a simplified response for easier testing
        return {
            "query": query,
            "format": format_str,
            "summary": result.summary,
            "processing_time_seconds": processing_time,
            "sources_count": len(result.sources) if result.sources else 0,
            "content": result.sections[0].content if result.sections else {}
        }
    
    except Exception as e:
        print(f"Error in test_generate: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating test content: {str(e)}")