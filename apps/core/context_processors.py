from .access import user_role


def navigation_context(request):
    return {"current_role": user_role(request.user)}
