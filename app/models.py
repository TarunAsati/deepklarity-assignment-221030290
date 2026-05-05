from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


json_field = JSON().with_variant(JSONB, "postgresql")


class RecipeRecord(Base):
    __tablename__ = "recipes"
    __table_args__ = (UniqueConstraint("url", name="uq_recipes_url"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    cuisine: Mapped[str | None] = mapped_column(String(120))
    prep_time: Mapped[str | None] = mapped_column(String(60))
    cook_time: Mapped[str | None] = mapped_column(String(60))
    total_time: Mapped[str | None] = mapped_column(String(60))
    servings: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[str | None] = mapped_column(String(40))
    ingredients: Mapped[list] = mapped_column(json_field, nullable=False, default=list)
    instructions: Mapped[list] = mapped_column(json_field, nullable=False, default=list)
    nutrition_estimate: Mapped[dict] = mapped_column(json_field, nullable=False, default=dict)
    substitutions: Mapped[list] = mapped_column(json_field, nullable=False, default=list)
    shopping_list: Mapped[dict] = mapped_column(json_field, nullable=False, default=dict)
    related_recipes: Mapped[list] = mapped_column(json_field, nullable=False, default=list)
    raw_scraped_content: Mapped[dict] = mapped_column(json_field, nullable=False, default=dict)
    page_title: Mapped[str | None] = mapped_column(String(255))
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
