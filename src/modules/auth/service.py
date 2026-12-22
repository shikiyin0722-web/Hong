from redis.asyncio.client import Redis
from src.modules.captcha.service import CaptchaService
from sqlalchemy.ext.asyncio import AsyncSession
from src.modules.auth.schema import LoginRequest, TokenResponse
from src.modules.captcha.schema import CaptchaVerifyRequest
from src.modules.user.repository import UserRepository
from src.modules.audit.service import AuditService
from src.core.exceptions import BizException
from src.utils.password_utils import verify_password
from src.utils.jwt_utils import encode_jwt
from datetime import datetime
from loguru import logger


# 未来推荐，每个svc 注入 db: AsyncSession 和 redis: Redis

class AuthService:
    # V2 统一登录失败码：10005 用户名或密码错误（用户不存在与密码错误合并，
    # 不得泄露是哪个字段错了）
    ERR_LOGIN_FAILED = 10005

    def __init__(self, db: AsyncSession, redis: Redis, ip_address: str | None = None):
        self.db = db
        self.captcha_svc = CaptchaService(redis)
        self.user_repo = UserRepository(db)
        self.audit = AuditService(db)
        self.ip_address = ip_address

    async def _audit_login_fail(self, username: str, reason: str) -> None:
        """登录失败审计（auth-plan Task1）：detail 记原因，user_id 可空"""
        await self.audit.record(
            None, "login_fail", "auth", target_id=None,
            detail={"username": username, "reason": reason},
            ip_address=self.ip_address,
        )

    async def login(self, data: LoginRequest) -> TokenResponse:
        # 1. 校验验证码
        captcha_verify_req = CaptchaVerifyRequest(
            key=data.captcha_key,
            code=data.captcha_code,
        )
        try:
            await self.captcha_svc.verify_captcha(captcha_verify_req)
        except BizException as e:
            # 验证码不存在/过期/错误（10001/10002）也记一次登录失败审计
            await self._audit_login_fail(data.username, str(e.message))
            raise

        # 2. 走到这里说明校验通过。查询用户信息
        user = await self.user_repo.get_by_username(data.username)
        if not user:
            await self._audit_login_fail(data.username, "用户不存在")
            raise BizException(code=self.ERR_LOGIN_FAILED, message="用户名或密码错误")

        if not user.is_active:
            raise BizException(code=10004, message="用户已被禁用")

        # 3. 校验密码
        if not verify_password(data.password, user.hashed_password):
            await self._audit_login_fail(data.username, "密码错误")
            raise BizException(code=self.ERR_LOGIN_FAILED, message="用户名或密码错误")

        # 5. 更新最后一次登录时间
        user.last_login = datetime.now()
        await self.user_repo.update(user)

        # V2：payload 增加 role_codes（角色 code 列表，仅用于前端展示/菜单渲染；
        # 服务端权限判定仍实时查库，改角色权限后下一次请求即生效，无需重登）
        role_codes = [r.code for r in (user.roles or [])]
        payload = {
            "sub": str(user.id),
            "username": user.username,
            "email": user.email,
            "role_codes": role_codes,
        }

        token = encode_jwt(payload)
        logger.info(f"生成token: {token}")

        # 登录成功审计
        await self.audit.record(
            user, "login_success", "auth", target_id=user.id,
            detail={"username": user.username},
            ip_address=self.ip_address,
        )

        return TokenResponse(access_token=token)
