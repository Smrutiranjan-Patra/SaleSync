from fastapi import APIRouter, status
from sqlalchemy import func, or_, select

from app.core.deps import AdminOnly, DbSession, PageParams
from app.core.errors import BadRequest, Conflict, NotFound
from app.core.security import hash_password
from app.models import Role, User
from app.schemas import Page, UserCreate, UserOut, UserUpdate
from app.services.common import like, paginate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserOut])
def list_users(
    db: DbSession,
    _: AdminOnly,
    params: PageParams,
    search: str | None = None,
    role: Role | None = None,
):
    stmt = select(User).order_by(User.full_name)
    if search:
        stmt = stmt.where(or_(User.full_name.ilike(like(search)), User.email.ilike(like(search))))
    if role:
        stmt = stmt.where(User.role == role)
    items, total = paginate(db, stmt, params)
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: DbSession, _: AdminOnly):
    if db.scalar(select(User.id).where(func.lower(User.email) == data.email.lower())):
        raise Conflict("email_taken", "A user with this email already exists.")
    user = User(
        email=data.email.lower(),
        full_name=data.full_name,
        role=data.role,
        hashed_password=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, db: DbSession, admin: AdminOnly):
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("user_not_found", "User not found.")
    changes = data.model_dump(exclude_unset=True)
    if user.id == admin.id and (changes.get("is_active") is False or changes.get("role", Role.admin) != Role.admin):
        raise BadRequest("self_lockout", "You cannot deactivate yourself or remove your own admin role.")
    if "password" in changes:
        password = changes.pop("password")
        if password:
            user.hashed_password = hash_password(password)
    for field, value in changes.items():
        if value is not None:
            setattr(user, field, value)
    db.commit()
    return user
