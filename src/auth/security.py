import bcrypt


def hash_password(password):

    hashed = bcrypt.hashpw(
        password.encode(),
        bcrypt.gensalt()
    )

    return hashed.decode()


def verify_password(
    password,
    hashed_password
):

    # bcrypt raises on anything longer than 72 bytes
    if len(password.encode()) > 72:
        return False

    return bcrypt.checkpw(
        password.encode(),
        hashed_password.encode()
    )
