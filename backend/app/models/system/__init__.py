"""系统域模型。"""

from app.models.system.dept import Dept
from app.models.system.menu import Menu
from app.models.system.role import Role, role_depts, role_menus, user_roles
from app.models.system.user import User

__all__ = ["Dept", "Menu", "Role", "User", "role_depts", "role_menus", "user_roles"]
