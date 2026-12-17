def org(call, owner):
    o = call(owner, "POST", "/organizations", {"name": owner + " shop"}, 201)
    return "/organizations/" + o["org_id"]


def invite(call, workspace, email="agent", role="agent"):
    return call(
        "alice",
        "POST",
        workspace + "/invitations",
        {"email": email + "@example.test", "role": role},
        201,
    )


def join(call, workspace, uid, role):
    token = invite(call, workspace, uid, role)["token"]
    return call(uid, "POST", "/invitations/accept", {"token": token})
