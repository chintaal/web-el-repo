from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload
from typing import List

from app.database import get_db
from app.models.area import Area
from app.models.topic import Topic
from app.modules.core.api.ownership import (
    apply_learner_filter,
    current_learner_or_401,
    topic_visible,
)
from app.schemas.area import (
    AreaCreate,
    AreaUpdate,
    AreaResponse,
    AreaDetailResponse,
    AreaReorderRequest,
    TopicBrief,
)

from app.auth.dependencies import require_current_learner

router = APIRouter(prefix="/areas", tags=["areas"], dependencies=[Depends(require_current_learner)])


def _get_area_or_404(db: Session, area_id: int) -> Area:
    area = (
        apply_learner_filter(db.query(Area), Area, db)
        .options(selectinload(Area.topics).selectinload(Topic.books))
        .filter(Area.id == area_id)
        .first()
    )
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")
    return area


@router.post("/", response_model=AreaResponse, status_code=status.HTTP_201_CREATED)
def create_area(area_in: AreaCreate, db: Session = Depends(get_db)):
    """Create a new area."""
    learner_id = current_learner_or_401(db).id
    existing = apply_learner_filter(
        db.query(Area).filter(Area.name == area_in.name), Area, db
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Area with this name already exists")

    max_order = (
        apply_learner_filter(db.query(Area), Area, db)
        .order_by(Area.sort_order.desc())
        .first()
    )
    next_order = (max_order.sort_order + 1) if max_order else 0

    area = Area(
        learner_id=learner_id,
        name=area_in.name,
        description=area_in.description,
        icon=area_in.icon,
        color=area_in.color,
        sort_order=next_order,
    )
    db.add(area)
    db.commit()
    db.refresh(area)
    return area


@router.get("/", response_model=List[AreaDetailResponse])
def list_areas(db: Session = Depends(get_db)):
    """List all areas with topic counts."""
    areas = (
        apply_learner_filter(db.query(Area), Area, db)
        .options(selectinload(Area.topics).selectinload(Topic.books))
        .order_by(Area.sort_order)
        .all()
    )
    result = []
    for area in areas:
        topics_brief = []
        for t in sorted((topic for topic in area.topics if topic_visible(topic, db)), key=lambda x: x.sort_order):
            topics_brief.append(TopicBrief(
                id=t.id,
                name=t.name,
                icon=t.icon,
                color=t.color,
                sort_order=t.sort_order,
                book_count=len(t.books),
            ))
        result.append(AreaDetailResponse(
            id=area.id,
            name=area.name,
            description=area.description,
            icon=area.icon,
            color=area.color,
            sort_order=area.sort_order,
            created_at=area.created_at,
            updated_at=area.updated_at,
            topics=topics_brief,
        ))
    return result


@router.get("/{area_id}", response_model=AreaDetailResponse)
def get_area(area_id: int, db: Session = Depends(get_db)):
    """Get a specific area with its topics."""
    area = _get_area_or_404(db, area_id)

    topics_brief = []
    for t in sorted((topic for topic in area.topics if topic_visible(topic, db)), key=lambda x: x.sort_order):
        topics_brief.append(TopicBrief(
            id=t.id,
            name=t.name,
            icon=t.icon,
            color=t.color,
            sort_order=t.sort_order,
            book_count=len(t.books),
        ))

    return AreaDetailResponse(
        id=area.id,
        name=area.name,
        description=area.description,
        icon=area.icon,
        color=area.color,
        sort_order=area.sort_order,
        created_at=area.created_at,
        updated_at=area.updated_at,
        topics=topics_brief,
    )


@router.put("/{area_id}", response_model=AreaResponse)
def update_area(area_id: int, area_update: AreaUpdate, db: Session = Depends(get_db)):
    """Update an area."""
    area = _get_area_or_404(db, area_id)

    update_data = area_update.model_dump(exclude_unset=True)

    if "name" in update_data and update_data["name"] != area.name:
        existing = apply_learner_filter(
            db.query(Area).filter(Area.name == update_data["name"]), Area, db
        ).first()
        if existing:
            raise HTTPException(status_code=409, detail="Area with this name already exists")

    for field, value in update_data.items():
        setattr(area, field, value)

    db.commit()
    db.refresh(area)
    return area


@router.delete("/{area_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_area(area_id: int, db: Session = Depends(get_db)):
    """Delete an area and all its topics (books become unassigned)."""
    area = _get_area_or_404(db, area_id)
    db.delete(area)
    db.commit()
    return None


@router.post("/reorder", status_code=status.HTTP_204_NO_CONTENT)
def reorder_areas(req: AreaReorderRequest, db: Session = Depends(get_db)):
    """Reorder areas by providing ordered list of IDs."""
    for idx, area_id in enumerate(req.ordered_ids):
        area = apply_learner_filter(db.query(Area).filter(Area.id == area_id), Area, db).first()
        if area:
            area.sort_order = idx
    db.commit()
    return None


@router.get("/search/{query}", response_model=List[AreaResponse])
def search_areas(query: str, db: Session = Depends(get_db)):
    """Search areas by name."""
    areas = (
        apply_learner_filter(db.query(Area).filter(Area.name.ilike(f"%{query}%")), Area, db)
        .order_by(Area.sort_order)
        .all()
    )
    return areas
