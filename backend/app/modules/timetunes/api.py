from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import uuid

from app.database import get_db
from app.models.topic import Topic
from app.modules.core.api.ownership import current_learner_id
from app.modules.timetunes import schemas
from app.modules.timetunes import models
from app.modules.timetunes import crud

router = APIRouter(
    tags=["timetunes"],
    responses={404: {"description": "Not found"}},
)


def _validate_topic(db: Session, learner_id: int, topic_id: Optional[int]) -> None:
    if topic_id is None:
        return
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.learner_id == learner_id).first()
    if topic is None:
        raise HTTPException(status_code=404, detail="Topic not found")


# Time Entries endpoints
@router.post("/time-entries/", response_model=schemas.TimeEntryResponse)
def create_time_entry(
    time_entry: schemas.TimeEntryCreate,
    db: Session = Depends(get_db),
):
    """Create a new time entry"""
    learner_id = current_learner_id(db)
    _validate_topic(db, learner_id, time_entry.topic_id)
    return crud.create_time_entry(db=db, learner_id=learner_id, time_entry=time_entry)


@router.get("/time-entries/", response_model=List[schemas.TimeEntryResponse])
def get_time_entries(
    skip: int = 0,
    limit: int = 100,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    project_id: Optional[str] = None,
    tag_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Get all time entries with optional filtering"""
    learner_id = current_learner_id(db)
    return crud.get_time_entries(
        db=db,
        learner_id=learner_id,
        skip=skip,
        limit=limit,
        start_date=start_date,
        end_date=end_date,
        project_id=project_id,
        tag_id=tag_id,
    )


@router.get("/time-entries/{time_entry_id}", response_model=schemas.TimeEntryResponse)
def get_time_entry(time_entry_id: str, db: Session = Depends(get_db)):
    """Get a specific time entry by ID"""
    learner_id = current_learner_id(db)
    time_entry = crud.get_time_entry(db=db, learner_id=learner_id, time_entry_id=time_entry_id)
    if time_entry is None:
        raise HTTPException(status_code=404, detail="Time entry not found")
    return time_entry


@router.put("/time-entries/{time_entry_id}", response_model=schemas.TimeEntryResponse)
def update_time_entry(
    time_entry_id: str,
    time_entry: schemas.TimeEntryUpdate,
    db: Session = Depends(get_db),
):
    """Update a time entry"""
    learner_id = current_learner_id(db)
    db_time_entry = crud.get_time_entry(db=db, learner_id=learner_id, time_entry_id=time_entry_id)
    if db_time_entry is None:
        raise HTTPException(status_code=404, detail="Time entry not found")
    _validate_topic(db, learner_id, time_entry.topic_id)
    return crud.update_time_entry(db=db, learner_id=learner_id, time_entry_id=time_entry_id, time_entry=time_entry)


@router.delete("/time-entries/{time_entry_id}", response_model=schemas.TimeEntryResponse)
def delete_time_entry(time_entry_id: str, db: Session = Depends(get_db)):
    """Delete a time entry"""
    learner_id = current_learner_id(db)
    db_time_entry = crud.get_time_entry(db=db, learner_id=learner_id, time_entry_id=time_entry_id)
    if db_time_entry is None:
        raise HTTPException(status_code=404, detail="Time entry not found")
    return crud.delete_time_entry(db=db, learner_id=learner_id, time_entry_id=time_entry_id)


# Projects endpoints
@router.post("/projects/", response_model=schemas.ProjectResponse)
def create_project(
    project: schemas.ProjectCreate,
    db: Session = Depends(get_db),
):
    """Create a new project"""
    learner_id = current_learner_id(db)
    return crud.create_project(db=db, learner_id=learner_id, project=project)


@router.get("/projects/", response_model=List[schemas.ProjectResponse])
def get_projects(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """Get all projects"""
    learner_id = current_learner_id(db)
    return crud.get_projects(db=db, learner_id=learner_id, skip=skip, limit=limit)


@router.get("/projects/{project_id}", response_model=schemas.ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    """Get a specific project by ID"""
    learner_id = current_learner_id(db)
    project = crud.get_project(db=db, learner_id=learner_id, project_id=project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.put("/projects/{project_id}", response_model=schemas.ProjectResponse)
def update_project(
    project_id: str,
    project: schemas.ProjectUpdate,
    db: Session = Depends(get_db),
):
    """Update a project"""
    learner_id = current_learner_id(db)
    db_project = crud.get_project(db=db, learner_id=learner_id, project_id=project_id)
    if db_project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return crud.update_project(db=db, learner_id=learner_id, project_id=project_id, project=project)


@router.delete("/projects/{project_id}", response_model=schemas.ProjectResponse)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    """Delete a project"""
    learner_id = current_learner_id(db)
    db_project = crud.get_project(db=db, learner_id=learner_id, project_id=project_id)
    if db_project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return crud.delete_project(db=db, learner_id=learner_id, project_id=project_id)


# Tags endpoints
@router.post("/tags/", response_model=schemas.TagResponse)
def create_tag(
    tag: schemas.TagCreate,
    db: Session = Depends(get_db),
):
    """Create a new tag"""
    learner_id = current_learner_id(db)
    return crud.create_tag(db=db, learner_id=learner_id, tag=tag)


@router.get("/tags/", response_model=List[schemas.TagResponse])
def get_tags(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """Get all tags"""
    learner_id = current_learner_id(db)
    return crud.get_tags(db=db, learner_id=learner_id, skip=skip, limit=limit)


@router.get("/tags/{tag_id}", response_model=schemas.TagResponse)
def get_tag(tag_id: str, db: Session = Depends(get_db)):
    """Get a specific tag by ID"""
    learner_id = current_learner_id(db)
    tag = crud.get_tag(db=db, learner_id=learner_id, tag_id=tag_id)
    if tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return tag


@router.put("/tags/{tag_id}", response_model=schemas.TagResponse)
def update_tag(
    tag_id: str,
    tag: schemas.TagUpdate,
    db: Session = Depends(get_db),
):
    """Update a tag"""
    learner_id = current_learner_id(db)
    db_tag = crud.get_tag(db=db, learner_id=learner_id, tag_id=tag_id)
    if db_tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return crud.update_tag(db=db, learner_id=learner_id, tag_id=tag_id, tag=tag)


@router.delete("/tags/{tag_id}", response_model=schemas.TagResponse)
def delete_tag(tag_id: str, db: Session = Depends(get_db)):
    """Delete a tag"""
    learner_id = current_learner_id(db)
    db_tag = crud.get_tag(db=db, learner_id=learner_id, tag_id=tag_id)
    if db_tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return crud.delete_tag(db=db, learner_id=learner_id, tag_id=tag_id)


# Analytics endpoints
@router.get("/analytics/summary", response_model=schemas.TimeSummary)
def get_time_summary(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Get time tracking summary statistics"""
    learner_id = current_learner_id(db)
    if not start_date:
        # Default to last 30 days
        start_date = datetime.now() - timedelta(days=30)

    if not end_date:
        end_date = datetime.now()

    return crud.get_time_summary(
        db=db,
        learner_id=learner_id,
        start_date=start_date,
        end_date=end_date,
        project_id=project_id,
    )


@router.get("/analytics/by-project", response_model=List[schemas.ProjectTimeSummary])
def get_time_by_project(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    """Get time tracked grouped by project"""
    learner_id = current_learner_id(db)
    if not start_date:
        # Default to last 30 days
        start_date = datetime.now() - timedelta(days=30)

    if not end_date:
        end_date = datetime.now()

    return crud.get_time_by_project(
        db=db,
        learner_id=learner_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/analytics/by-tag", response_model=List[schemas.TagTimeSummary])
def get_time_by_tag(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    """Get time tracked grouped by tag"""
    learner_id = current_learner_id(db)
    if not start_date:
        # Default to last 30 days
        start_date = datetime.now() - timedelta(days=30)

    if not end_date:
        end_date = datetime.now()

    return crud.get_time_by_tag(
        db=db,
        learner_id=learner_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/analytics/by-day", response_model=List[schemas.DailyTimeSummary])
def get_time_by_day(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Get time tracked grouped by day"""
    learner_id = current_learner_id(db)
    if not start_date:
        # Default to last 30 days
        start_date = datetime.now() - timedelta(days=30)

    if not end_date:
        end_date = datetime.now()

    return crud.get_time_by_day(
        db=db,
        learner_id=learner_id,
        start_date=start_date,
        end_date=end_date,
        project_id=project_id,
    )
