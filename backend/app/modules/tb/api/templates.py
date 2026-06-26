"""
Cut Templates API
=================
REST endpoints for managing reusable cut layout templates.

Templates let users save a set of cuts from one page and replay the same
geometric layout on any other page in any book. This is useful when a
textbook has a consistent page structure (e.g. all theorem pages look
the same — heading at top, proof below, exercises at bottom).

Endpoints:
  POST   /templates/          — Create a new template from cut data
  GET    /templates/          — List all templates
  GET    /templates/{id}      — Get a specific template
  PATCH  /templates/{id}      — Update a template's cuts or metadata
  DELETE /templates/{id}      — Delete a template
  POST   /templates/{id}/apply — Apply a template to a specific book page
                                  (creates real cuts from the template's geometry)

Related files:
  - backend/app/modules/tb/models/template.py  — ORM model (stores cuts_data as JSONB)
  - backend/app/modules/tb/schemas/template.py — Pydantic schemas
  - backend/app/modules/tb/models/cut.py       — cuts created from template apply
  - frontend/src/lib/api/client.ts             — frontend calls
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.modules.tb.models.template import Template
from app.modules.tb.models.cut import Cut
from app.modules.tb.models.book import Book
from app.modules.tb.schemas.template import (
    TemplateCreate,
    TemplateUpdate,
    TemplateResponse,
    TemplateApplyRequest,
    CutTemplateData,
)

router = APIRouter(prefix="/templates", tags=["templates"])


@router.post("/", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def create_template(template: TemplateCreate, db: Session = Depends(get_db)):
    """Create a new cut template"""
    # Store as native JSONB — no manual serialization needed
    cuts_list = [cut.model_dump() for cut in template.cuts]
    
    db_template = Template(
        name=template.name,
        description=template.description,
        cuts_data=cuts_list,
    )
    
    db.add(db_template)
    db.commit()
    db.refresh(db_template)
    
    # Return with parsed cuts
    return TemplateResponse(
        id=db_template.id,
        name=db_template.name,
        description=db_template.description,
        cuts=[CutTemplateData(**cut) for cut in db_template.cuts],
        created_at=db_template.created_at,
        updated_at=db_template.updated_at,
    )


@router.get("/", response_model=List[TemplateResponse])
def list_templates(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """List all templates"""
    templates = db.query(Template).offset(skip).limit(limit).all()
    
    return [
        TemplateResponse(
            id=t.id,
            name=t.name,
            description=t.description,
            cuts=[CutTemplateData(**cut) for cut in t.cuts],
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in templates
    ]


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(template_id: int, db: Session = Depends(get_db)):
    """Get a specific template by ID"""
    template = db.query(Template).filter(Template.id == template_id).first()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return TemplateResponse(
        id=template.id,
        name=template.name,
        description=template.description,
        cuts=[CutTemplateData(**cut) for cut in template.cuts],
        created_at=template.created_at,
        updated_at=template.updated_at,
    )


@router.put("/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: int,
    template_update: TemplateUpdate,
    db: Session = Depends(get_db),
):
    """Update a template"""
    template = db.query(Template).filter(Template.id == template_id).first()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Update fields
    update_data = template_update.model_dump(exclude_unset=True)
    
    if "cuts" in update_data:
        # Store as native JSONB
        update_data["cuts_data"] = [cut.model_dump() for cut in update_data["cuts"]]
        del update_data["cuts"]
    
    for field, value in update_data.items():
        setattr(template, field, value)
    
    db.commit()
    db.refresh(template)
    
    return TemplateResponse(
        id=template.id,
        name=template.name,
        description=template.description,
        cuts=[CutTemplateData(**cut) for cut in template.cuts],
        created_at=template.created_at,
        updated_at=template.updated_at,
    )


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: int, db: Session = Depends(get_db)):
    """Delete a template"""
    template = db.query(Template).filter(Template.id == template_id).first()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    db.delete(template)
    db.commit()
    
    return None


@router.post("/{template_id}/apply", response_model=List[dict])
def apply_template(
    template_id: int,
    request: TemplateApplyRequest,
    db: Session = Depends(get_db),
):
    """
    Apply a template to one or more pages.
    Creates cuts based on the template's configuration.
    """
    # Get template
    template = db.query(Template).filter(Template.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Verify book exists
    book = db.query(Book).filter(Book.id == request.book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    # Verify all page numbers are valid
    for page_num in request.page_numbers:
        if page_num < 1 or page_num > book.total_pages:
            raise HTTPException(
                status_code=400,
                detail=f"Page {page_num} is out of range (1-{book.total_pages})"
            )
    
    # If replace_existing, delete existing cuts on these pages
    if request.replace_existing:
        db.query(Cut).filter(
            Cut.book_id == request.book_id,
            Cut.page_number.in_(request.page_numbers)
        ).delete(synchronize_session=False)
    
    # Create cuts for each page
    created_cuts = []
    template_cuts = template.cuts
    
    for page_num in request.page_numbers:
        for cut_data in template_cuts:
            new_cut = Cut(
                book_id=request.book_id,
                page_number=page_num,
                x=cut_data["x"],
                y=cut_data["y"],
                width=cut_data["width"],
                height=cut_data["height"],
                section_type=cut_data["section_type"],
                section_order=cut_data["section_order"],
                card_type="basic",
            )
            db.add(new_cut)
            created_cuts.append(new_cut)
    
    db.commit()
    
    # Refresh all cuts to get IDs
    for cut in created_cuts:
        db.refresh(cut)
    
    return [
        {
            "id": cut.id,
            "book_id": cut.book_id,
            "page_number": cut.page_number,
            "section_type": cut.section_type,
        }
        for cut in created_cuts
    ]
