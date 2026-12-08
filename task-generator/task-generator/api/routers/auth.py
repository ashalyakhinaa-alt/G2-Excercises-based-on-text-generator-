"""Регистрация и вход. Учётные записи общие с Streamlit-приложением (config.yaml)."""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from .. import security
from ..schemas import (
    COMMON_RESPONSES, ErrorResponse, LoginRequest, RegisterRequest,
    TokenResponse, UserPublic,
)

router = APIRouter(prefix="/auth", tags=["Авторизация"])

_BAD_CREDENTIALS = {401: {"model": ErrorResponse, "description": "Неверный логин или пароль."}}


def _issue_token(user: dict) -> TokenResponse:
    token, expires_in = security.create_access_token(user["username"])
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserPublic(**user))


def _login(username: str, password: str) -> TokenResponse:
    user = security.authenticate_user(username, password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _issue_token(user)


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация",
    operation_id="register",
    responses={409: {"model": ErrorResponse, "description": "Логин или email уже заняты."}},
)
def register(payload: RegisterRequest):
    """Создаёт учётную запись (пароль хранится как bcrypt-хэш).

    Запись добавляется в тот же `config.yaml`, что использует Streamlit, поэтому
    с этим логином можно войти и на сайте. Токен после регистрации **не выдаётся** —
    войдите через `POST /auth/login` или `POST /auth/token`.
    """
    try:
        user = security.register_user(
            payload.username, payload.password, payload.email,
            payload.first_name, payload.last_name,
        )
    except security.UserExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return UserPublic(**user)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Вход (форма OAuth2) — для кнопки Authorize в Swagger",
    operation_id="login_form",
    responses=_BAD_CREDENTIALS,
)
def token(form: OAuth2PasswordRequestForm = Depends()):
    """Вход в формате OAuth2 Password Flow (`application/x-www-form-urlencoded`).

    Именно этот эндпоинт использует кнопка **Authorize** в Swagger UI: введите
    логин и пароль — и остальные запросы пойдут с токеном автоматически.
    Для обычных клиентов удобнее JSON-вариант `POST /auth/login`.
    """
    return _login(form.username, form.password)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Вход (JSON)",
    operation_id="login_json",
    responses=_BAD_CREDENTIALS,
)
def login(payload: LoginRequest):
    """То же, что `/auth/token`, но с JSON-телом `{"username": ..., "password": ...}`.

    В ответе — JWT и данные пользователя. Передавайте токен в заголовке
    `Authorization: Bearer <access_token>`. Срок жизни — поле `expires_in` (секунды).
    """
    return _login(payload.username, payload.password)


@router.get(
    "/me",
    response_model=UserPublic,
    summary="Текущий пользователь",
    operation_id="get_me",
    responses=COMMON_RESPONSES,
)
def me(username: str = Depends(security.get_current_username)):
    """Возвращает данные пользователя, которому принадлежит токен. Удобно для проверки токена."""
    found = security.find_user(username)
    return UserPublic(**security.public_user(*found))
