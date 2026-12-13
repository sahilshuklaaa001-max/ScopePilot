from app.project_store.security import capability_digest, new_capability, verify_capability


def test_capabilities_are_random_and_verified_by_digest():
    token = new_capability()
    other = new_capability()
    assert token != other
    digest = capability_digest(token)
    assert token != digest
    assert verify_capability(token, digest)
    assert not verify_capability(other, digest)
