"""Authentication / registration business logic.

Pure functions — no Telegram I/O. Handlers call these and send messages.
"""

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from apps.tgbot.constants import ROLE_PARTICIPANT
from apps.tgbot.models import Authorization, CustomUser, Standings


def get_authorization(telegram_id):
    """Return the :class:`Authorization` for a Telegram id, or ``None``."""
    return Authorization.objects.filter(telegram_id=str(telegram_id)).first()


def get_custom_user(telegram_id):
    """Return the :class:`CustomUser` linked to a Telegram id, or ``None``."""
    auth = get_authorization(telegram_id)
    if auth is None:
        return None
    try:
        return CustomUser.objects.get(username_id=auth.id)
    except CustomUser.DoesNotExist:
        return None


def is_registered(telegram_id):
    return get_authorization(telegram_id) is not None


def is_authorized(telegram_id):
    user = get_custom_user(telegram_id)
    return user is not None and user.is_authorized


def register_user(
    *, uid, full_name, date_of_birth, phone_number, telegram_nickname, telegram_id, password
):
    """Create an :class:`Authorization` (and its user/standings) for a new member.

    Returns the created instance, or ``None`` if the user is already registered.
    """
    if Authorization.objects.filter(telegram_id=str(telegram_id)).exists():
        return None

    auth_user = Authorization.objects.create(
        uid=uid,
        registration_datetime=timezone.now(),
        full_name=full_name,
        date_of_birth=date_of_birth,
        phone_number=phone_number,
        telegram_nickname=telegram_nickname,
        telegram_id=telegram_id,
        role_id=ROLE_PARTICIPANT,
    )

    CustomUser.objects.filter(username_id=auth_user.id).update(password=make_password(password))

    standings_entry = Standings.objects.filter(
        participant_telegram=auth_user, full_name=auth_user.full_name
    )
    if not standings_entry.exists():
        Standings.objects.create(participant_telegram=auth_user, full_name=auth_user.full_name)

    return auth_user


def set_password(telegram_id, new_password):
    """Update the password for a registered user. Returns ``False`` if unknown."""
    auth = get_authorization(telegram_id)
    if auth is None:
        return False
    CustomUser.objects.filter(username_id=auth.id).update(password=make_password(new_password))
    return True


def verify_password(telegram_id, password):
    """Check ``password`` against the stored hash."""
    user = get_custom_user(telegram_id)
    if user is None:
        return False
    return check_password(password, user.password)


def login_user(telegram_id):
    """Mark a user as authorized and update ``last_login``."""
    user = get_custom_user(telegram_id)
    if user is None:
        return None
    user.last_login = timezone.now()
    user.is_authorized = True
    user.save()
    return user


def logout_user(telegram_id):
    """Mark a user as not authorized."""
    user = get_custom_user(telegram_id)
    if user is None:
        return None
    user.is_authorized = False
    user.save()
    return user
