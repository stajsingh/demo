"""Optional Vault Transit adapter, used by a backend service, outside model context."""
import base64
import os
import hvac


def encrypt_for_backend(value: bytes) -> str:
    # VAULT_TOKEN comes from a local Vault Agent token sink or injected runtime secret.
    # Production auth should use the workload's identity and a narrowly scoped Vault policy.
    address = os.environ["VAULT_ADDR"]
    if not address.startswith("https://"):
        raise ValueError("Vault must use TLS.")
    client = hvac.Client(url=address, token=os.environ["VAULT_TOKEN"], timeout=10)
    result = client.secrets.transit.encrypt_data(
        name="agent-pii", plaintext=base64.b64encode(value).decode(),
    )
    return result["data"]["ciphertext"]
