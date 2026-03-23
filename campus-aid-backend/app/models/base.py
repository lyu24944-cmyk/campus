"""
SQLAlchemy 2.0 Declarative Base
所有模型继承自此 Base，Alembic 迁移通过 Base.metadata 自动发现表。
"""

from sqlalchemy.orm import DeclarativeBase, MappedAsDataclass


class Base(DeclarativeBase):
    """声明式基类，所有 ORM 模型必须继承此类"""
    pass
