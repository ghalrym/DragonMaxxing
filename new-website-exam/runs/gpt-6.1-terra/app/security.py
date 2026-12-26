import hashlib, hmac, os

def hash_password(password):
    salt = os.urandom(16).hex()
    return salt + '$' + hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
def check_password(password, stored):
    try:
        salt, digest = stored.split('$')
        return hmac.compare_digest(digest, hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex())
    except (ValueError, TypeError): return False
def token_hash(token): return hashlib.sha256(token.encode()).hexdigest()
