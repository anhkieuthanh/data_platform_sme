import os
from keycloak import KeycloakAdmin

KEYCLOAK_URL = os.getenv("KEYCLOAK_URL", "http://keycloak:8080")
KEYCLOAK_ADMIN_USER = os.getenv("KEYCLOAK_ADMIN_USER", "admin")
KEYCLOAK_ADMIN_PASS = os.getenv("KEYCLOAK_ADMIN_PASS", "admin")
REALM_NAME = "data-platform"
CLIENT_ID = "portal-client"

class KeycloakService:
    @staticmethod
    def _get_admin_client(realm="master"):
        """Get authenticated KeycloakAdmin instance."""
        url = KEYCLOAK_URL
        if not url.endswith("/"):
            url += "/"
        return KeycloakAdmin(
            server_url=url,
            username=KEYCLOAK_ADMIN_USER,
            password=KEYCLOAK_ADMIN_PASS,
            realm_name=realm,
            user_realm_name="master",
            verify=False
        )

    @classmethod
    def initialize_keycloak(cls):
        """Auto-configure realm, client, protocol mapper, and default groups on startup."""
        try:
            print("[Keycloak] Initializing configuration...")
            admin = cls._get_admin_client(realm="master")
            
            # 1. Ensure 'data-platform' realm exists
            realms = admin.get_realms()
            if REALM_NAME not in [r["realm"] for r in realms]:
                print(f"[Keycloak] Creating realm '{REALM_NAME}'...")
                admin.create_realm({
                    "realm": REALM_NAME,
                    "enabled": True,
                    "registrationAllowed": True,
                    "registrationEmailAsUsername": True,
                    "rememberMe": True,
                    "resetPasswordAllowed": True,
                })
            
            # Switch to 'data-platform' realm for client setup
            admin = cls._get_admin_client(realm=REALM_NAME)
            
            # 2. Ensure 'portal-client' exists
            clients = admin.get_clients()
            if CLIENT_ID not in [c["clientId"] for c in clients]:
                print(f"[Keycloak] Creating client '{CLIENT_ID}'...")
                admin.create_client({
                    "clientId": CLIENT_ID,
                    "enabled": True,
                    "publicClient": True,
                    "directAccessGrantsEnabled": True,
                    "standardFlowEnabled": True,
                    "redirectUris": ["http://localhost:5173/*", "http://localhost:3000/*", "http://localhost:8000/*"],
                    "webOrigins": ["*"]
                })
            
            # 3. Ensure 'group-mapper' is added to 'portal-client'
            client_uuid = admin.get_client_id(CLIENT_ID)
            mappers = admin.get_mappers_from_client(client_uuid)
            if not any(m["name"] == "group-mapper" for m in mappers):
                print("[Keycloak] Adding group-mapper to client...")
                admin.add_mapper_to_client(client_uuid, {
                    "name": "group-mapper",
                    "protocol": "openid-connect",
                    "protocolMapper": "oidc-group-membership-mapper",
                    "consentRequired": False,
                    "config": {
                        "full.path": "false",
                        "id.token.claim": "true",
                        "access.token.claim": "true",
                        "claim.name": "groups",
                        "userinfo.token.claim": "true"
                    }
                })
                
            # 4. Ensure demo groups and users exist for dev compatibility
            groups = admin.get_groups()
            if not any(g["name"] == "tenant_a" for g in groups):
                print("[Keycloak] Creating default group 'tenant_a'...")
                admin.create_group({"name": "tenant_a"})
            if not any(g["name"] == "tenant_b" for g in groups):
                print("[Keycloak] Creating default group 'tenant_b'...")
                admin.create_group({"name": "tenant_b"})
                
            # Create a default admin user if not exists
            users = admin.get_users()
            demo_email = "sme-admin@example.com"
            if not any(u["username"] == demo_email for u in users):
                print(f"[Keycloak] Creating default user '{demo_email}'...")
                user_id = admin.create_user({
                    "username": demo_email,
                    "email": demo_email,
                    "enabled": True,
                    "firstName": "SME",
                    "lastName": "Admin",
                    "emailVerified": True,
                    "credentials": [{"value": "admin123", "type": "password", "temporary": False}]
                })
                # Add to tenant_a group
                group_info = admin.get_group_by_path("/tenant_a")
                admin.group_user_add(user_id, group_info["id"])
                
            print("[Keycloak] Initialization completed successfully.")
            return True
        except Exception as e:
            print(f"[Keycloak] Error initializing Keycloak: {str(e)}")
            return False

    @classmethod
    def create_tenant_group(cls, tenant_id: str) -> bool:
        """Create a new keycloak group for a tenant."""
        try:
            admin = cls._get_admin_client(realm=REALM_NAME)
            group_name = f"tenant_{tenant_id}"
            groups = admin.get_groups()
            if not any(g["name"] == group_name for g in groups):
                admin.create_group({"name": group_name})
                print(f"[Keycloak] Created tenant group: {group_name}")
            return True
        except Exception as e:
            print(f"[Keycloak] Failed to create tenant group: {str(e)}")
            return False

    @classmethod
    def add_user_to_tenant_group(cls, user_email: str, tenant_id: str) -> bool:
        """Find user by email and add them to the tenant group."""
        try:
            admin = cls._get_admin_client(realm=REALM_NAME)
            group_name = f"tenant_{tenant_id}"
            
            # Find group ID
            group_info = admin.get_group_by_path(f"/{group_name}")
            if not group_info:
                print(f"[Keycloak] Group {group_name} not found, creating it first.")
                cls.create_tenant_group(tenant_id)
                group_info = admin.get_group_by_path(f"/{group_name}")
                
            # Find user ID by email/username
            users = admin.get_users({"email": user_email})
            if not users:
                # Try finding by username
                users = admin.get_users({"username": user_email})
                
            if not users:
                print(f"[Keycloak] User {user_email} not found to add to group.")
                return False
                
            user_id = users[0]["id"]
            admin.group_user_add(user_id, group_info["id"])
            print(f"[Keycloak] Added user {user_email} to group {group_name}.")
            return True
        except Exception as e:
            print(f"[Keycloak] Failed to add user to tenant group: {str(e)}")
            return False
