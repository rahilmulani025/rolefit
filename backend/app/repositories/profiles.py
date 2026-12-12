from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser
from app.models.profile import Profile
from app.schemas.profile import ProfileUpdate


def get_or_create_profile(session: Session, user: AuthenticatedUser) -> Profile:
    profile = session.scalar(select(Profile).where(Profile.id == user.id))
    if profile is not None:
        return profile
    session.execute(
        insert(Profile)
        .values(id=user.id, full_name=user.initial_name)
        .on_conflict_do_nothing(index_elements=[Profile.id])
    )
    return session.scalars(select(Profile).where(Profile.id == user.id)).one()


def update_profile(session: Session, user: AuthenticatedUser, patch: ProfileUpdate) -> Profile:
    get_or_create_profile(session, user)
    return session.scalars(
        update(Profile)
        .where(Profile.id == user.id)
        .values(**patch.model_dump(exclude_unset=True, mode="json"))
        .returning(Profile)
        .execution_options(populate_existing=True)
    ).one()
