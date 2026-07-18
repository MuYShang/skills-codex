# Auth, Permission, Token, and CAPTCHA Project Catalog

Last researched: 2026-07-18

This reference collects mature open-source projects from GitHub and Gitee that are useful when designing authentication, authorization, token issuance, RBAC, SSO/IAM, and human verification systems. Treat it as a project-selection and architecture-reference guide, not as an endorsement that any project is automatically safe for production.

## Quick Selection

| Need | Best first references |
| --- | --- |
| Java project login, roles, permissions, SSO, JWT, API Key | Sa-Token, RuoYi-Vue-Plus |
| Standard OAuth2/OIDC token issuer in Spring | Spring Authorization Server, Pig |
| Enterprise IAM / SSO platform | Keycloak, ZITADEL, Logto, Casdoor, MaxKey |
| Federated login gateway for Kubernetes or internal systems | Dex, Authelia |
| Fine-grained resource permissions | Casbin, OpenFGA, SpiceDB, Permify |
| Admin system menu/button/data permissions | RuoYi-Vue, RuoYi-Vue-Plus, ruoyi-vue-pro |
| Java behavior CAPTCHA | tianai-captcha, AJ-Captcha |
| Simple Java image CAPTCHA | EasyCaptcha |
| Privacy-friendly PoW human verification | ALTCHA, mCaptcha |

## Recommended Architecture Paths

### Lightweight Java Admin System

Use when building a normal B-side backend, admin panel, internal tool, or SaaS management console.

```text
RuoYi-Vue-Plus
+ Sa-Token
+ tianai-captcha or AJ-Captcha
+ Redis for token/session/captcha state
```

Learn from:

- `RuoYi-Vue-Plus`: menu permission, button permission, data scope, tenant boundaries.
- `Sa-Token`: login, role permission, token/session model, SSO, API Key, parameter signing.
- `tianai-captcha` or `AJ-Captcha`: behavior verification before login, registration, SMS, password reset, and high-risk actions.

### Standard OAuth2/OIDC Token Center

Use when multiple apps, APIs, mobile clients, or third-party clients need standard OAuth2/OIDC flows.

```text
Spring Authorization Server or Keycloak/Logto/ZITADEL/Ory Hydra
+ resource servers validate JWT or introspect tokens
+ business apps keep local RBAC/data-scope rules
```

Learn from:

- `Spring Authorization Server`: Spring-native OAuth2 authorization server.
- `Pig`: production-style Spring Cloud OAuth2/RBAC integration.
- `Keycloak`, `Logto`, `ZITADEL`, `Ory Hydra`: mature token issuer and SSO patterns.

### Enterprise IAM / Identity Platform

Use when the product needs organization-level identity, SSO, MFA, lifecycle management, external IdP integration, or audit.

```text
Keycloak / ZITADEL / Logto / Casdoor / MaxKey
+ LDAP / SAML / OIDC / social IdP connectors
+ MFA / WebAuthn / passkey
+ audit and lifecycle management
```

For greenfield enterprise products, compare `Keycloak`, `ZITADEL`, and `Logto` first. For Chinese ecosystem and UI-first IAM references, compare `Casdoor` and `MaxKey`.

### Fine-Grained Authorization

Use when simple RBAC cannot express relationships such as:

- user can edit documents in a workspace
- group owners can invite members
- project maintainers can manage only their own repos
- tenant admins can manage scoped resources
- one resource inherits permissions from another resource

```text
Application authn: Keycloak/Logto/Sa-Token/etc.
+ authorization engine: OpenFGA / SpiceDB / Permify / Casbin
+ policy/model tests in CI
```

For most apps, start with `Casbin`. For large relationship-based permissions, study `OpenFGA` and `SpiceDB`.

## GitHub Projects

### Authentication, IAM, SSO, Token

| Project | Repo | Main role | Learn from it |
| --- | --- | --- | --- |
| Keycloak | https://github.com/keycloak/keycloak | Enterprise IAM and SSO | Realms, clients, users, groups, roles, OIDC/SAML, fine-grained authorization, user federation, MFA. |
| Spring Authorization Server | https://github.com/spring-projects/spring-authorization-server | OAuth2/OIDC authorization server | Authorization code flow, client registration, token issuance, JWKS, resource server integration. |
| Spring Security | https://github.com/spring-projects/spring-security | Spring security foundation | Authentication filters, authorization rules, OAuth2 client/resource server, security configuration. |
| Sa-Token | https://github.com/dromara/Sa-Token | Lightweight Java auth framework | Login, session, roles, permissions, SSO, OAuth2, JWT, API Key, parameter signing. |
| Ory Hydra | https://github.com/ory/hydra | Headless OAuth2/OIDC provider | Token issuance, consent/login orchestration, client management, JWKS, scalable OAuth2 service. |
| Ory Kratos | https://github.com/ory/kratos | Identity and user management | Registration, login, recovery, verification, MFA, profile management, identity schemas. |
| Logto | https://github.com/logto-io/logto | SaaS/AI auth infrastructure | OIDC/OAuth2.1, multi-tenancy, enterprise SSO, organization RBAC, SDKs, hosted sign-in. |
| ZITADEL | https://github.com/zitadel/zitadel | Enterprise identity infrastructure | Passkeys, MFA, OIDC, SAML, SCIM, token exchange, impersonation, delegated role management. |
| Casdoor | https://github.com/casdoor/casdoor | IAM with web UI | OAuth/OIDC/SAML/CAS/LDAP/SCIM, WebAuthn, TOTP, MFA, organization/application management. |
| Dex | https://github.com/dexidp/dex | Federated OIDC provider | Connector model for LDAP, SAML, GitHub, Google, Active Directory, Kubernetes auth. |
| Authelia | https://github.com/authelia/authelia | SSO/MFA portal for reverse proxies | Protecting web apps behind reverse proxies, 2FA, OIDC, access rules. |
| SuperTokens | https://github.com/supertokens/supertokens-core | App auth provider | Login, sessions, user management, passwordless/social login, Auth0/Firebase alternative patterns. |

### Permission and Authorization Engines

| Project | Repo | Main role | Learn from it |
| --- | --- | --- | --- |
| Casbin | https://github.com/apache/casbin | Access control library | ACL, RBAC, RBAC with domains/tenants, ABAC, RESTful rules, deny override, priority policies. |
| OpenFGA | https://github.com/openfga/openfga | Fine-grained authorization engine | Zanzibar-style relationship authorization, resource-specific permissions, model testing, SDKs. |
| SpiceDB | https://github.com/authzed/spicedb | Fine-grained authorization database | Scalable storage/querying of relationship permissions, ReBAC, caveats, large-system patterns. |
| Permify | https://github.com/Permify/permify | Authorization as a service | RBAC/ReBAC/ABAC DSL, multi-tenant authorization, centralized policy testing and debugging. |

### Admin Systems and Production-Style Examples

| Project | Repo | Main role | Learn from it |
| --- | --- | --- | --- |
| RuoYi-Vue | https://github.com/yangzongzhuan/RuoYi-Vue | Spring Boot + Vue admin permission system | JWT auth, dynamic menus, role permissions, button permissions, admin CRUD patterns. |
| RuoYi-Vue-Plus | https://github.com/dromara/RuoYi-Vue-Plus | Enhanced RuoYi admin platform | Sa-Token integration, multi-tenancy, data permissions, modern backend patterns. |
| ruoyi-vue-pro | https://github.com/YunaiV/ruoyi-vue-pro | Full admin/business platform | RBAC dynamic permissions, data permissions, SaaS tenants, third-party login, payment, CRM/ERP/MES modules. |
| Pig | https://github.com/pig-mesh/pig | Spring Cloud OAuth2 RBAC platform | Authorization service, gateway, user permission service, Spring Authorization Server integration. |

### Human Verification / CAPTCHA

| Project | Repo | Main role | Learn from it |
| --- | --- | --- | --- |
| tianai-captcha | https://github.com/dromara/tianai-captcha | Java behavior CAPTCHA | Slider, rotation, slide-restore, text-click captcha, Spring Boot starter, Redis/cache patterns, secondary verification. |
| AJ-Captcha | https://github.com/anji-plus/captcha | Behavior CAPTCHA | Sliding puzzle, text-click, frontend/backend interaction examples across web and mobile. |
| EasyCaptcha | https://github.com/ele-admin/EasyCaptcha | Java image CAPTCHA | GIF, Chinese, arithmetic captcha, Java Web integration, simple low-cost verification. |
| ALTCHA | https://github.com/altcha-org/altcha | PoW CAPTCHA alternative | Self-hosted proof-of-work challenge, privacy-first design, accessibility, no tracking/cookie model. |
| mCaptcha | https://github.com/mCaptcha/mCaptcha | PoW CAPTCHA backend | SHA256 proof-of-work, token issuance after PoW, replay protection, variable difficulty. |

## Gitee Projects

| Project | Repo | Main role | Learn from it |
| --- | --- | --- | --- |
| Sa-Token | https://gitee.com/dromara/sa-token | Lightweight Java auth framework | Chinese docs and demos for login, permissions, SSO, OAuth2, JWT, API Key, signatures. |
| MaxKey | https://gitee.com/dromara/MaxKey | IAM / IDaaS / SSO | OAuth2/OIDC, SAML, JWT, CAS, SCIM, RBAC, MFA, Captcha, LDAP/AD, audit. |
| JustAuth | https://gitee.com/yadong.zhang/JustAuth | Third-party login component | OAuth login for GitHub, Gitee, WeChat, DingTalk, Feishu, Google, Microsoft, etc. |
| TOPIAM EIAM | https://gitee.com/topiam/topiam-eiam | IAM platform | Unified identity, employee account management, SSO, OAuth2, SAML, IDaaS-style architecture. |
| RuoYi-Vue | https://gitee.com/y_project/RuoYi-Vue | Admin permission system | Spring Security, JWT, dynamic menu permissions, operation/button permissions. |
| RuoYi-Vue-Plus | https://gitee.com/dromara/RuoYi-Vue-Plus | Enhanced RuoYi admin platform | Sa-Token, multi-tenancy, data permission, modernized RuoYi implementation. |
| ruoyi-vue-pro | https://gitee.com/zhijiantianya/ruoyi-vue-pro | Full admin/business platform | RBAC, data permission, SaaS tenants, Flowable, third-party login, payment, business modules. |
| Pig | https://gitee.com/log4j/pig | Spring Cloud OAuth2 RBAC | Spring Authorization Server, gateway, user permission service, single/microservice deployment. |
| tianai-captcha | https://gitee.com/dromara/tianai-captcha | Java behavior CAPTCHA | Slider, rotation, slide-restore, text-click captcha, Spring Boot starter. |
| AJ-Captcha | https://gitee.com/anji-plus/captcha | Behavior CAPTCHA | Sliding puzzle, text-click, front/back integration examples. |
| EasyCaptcha | https://gitee.com/ele-admin/EasyCaptcha | Java image CAPTCHA | GIF, Chinese, arithmetic captcha, Java Web integration. |

## Design Checklists

### Permission Model Checklist

- Define resources first: user, tenant, organization, workspace, project, document, API, menu, button, data row.
- Separate identity, authentication, authorization, and audit.
- Prefer permission codes such as `user:create` and `project:deploy` over hard-coded role checks.
- Keep roles as bundles of permissions, not as scattered `if role == admin` logic.
- Model tenant/domain scope explicitly when the same user can have different roles in different organizations.
- Decide whether data permission is row-level, department-level, owner-level, or relationship-based.
- Add policy tests for high-risk permissions.
- Record deny rules and super-admin bypass rules explicitly.
- Log sensitive authorization decisions: actor, resource, action, result, reason, request id.

### Token Issuance Checklist

- Use short-lived access tokens; store longer-lived refresh tokens server-side or rotate them.
- Bind tokens to audience, issuer, client id, scopes, and subject.
- Keep browser session, API token, machine token, and one-time challenge token separate.
- Support token revocation, refresh-token rotation, and device/session logout.
- Publish or manage signing keys with JWKS when using JWT across services.
- Rotate signing keys and API keys with a planned overlap window.
- Never treat CAPTCHA success as login success; it is only a risk signal or precondition.
- For machine-to-machine calls, prefer client credentials, API keys with scopes, or signed requests.
- Record token issuance, refresh, revocation, and failed validation in audit logs.

### Human Verification Checklist

- Trigger human verification by risk: login failure bursts, registration, SMS send, password reset, anonymous write, scraping-like behavior.
- Store challenge state server-side or in a signed short-lived token.
- Bind challenge validation to action, user/session when present, IP/device signal when useful, and expiry time.
- Prevent replay by marking challenge ids or secondary tokens as used.
- Keep failure counters by account, IP, device, and action.
- Combine CAPTCHA with rate limiting and lockout/backoff; CAPTCHA alone is not bot defense.
- Provide accessible fallback when using image or behavior CAPTCHA.
- Prefer PoW CAPTCHA for privacy-sensitive, low-friction anti-abuse gates; prefer behavior CAPTCHA when user-visible verification is acceptable.

## Common Combinations

| Scenario | Suggested stack |
| --- | --- |
| New Java admin/backend | RuoYi-Vue-Plus + Sa-Token + Redis + tianai-captcha |
| Spring Cloud microservices | Pig + Spring Authorization Server + gateway auth + service-side permission checks |
| Enterprise SSO product | Keycloak or ZITADEL or Logto + app-local authorization |
| Chinese enterprise IAM reference | MaxKey or Casdoor + Sa-Token patterns for app-side auth |
| Complex resource sharing | Logto/Keycloak for identity + OpenFGA/SpiceDB for resource authorization |
| Simple service permissions | Casbin with RBAC domains/tenants |
| Anti-abuse form protection | ALTCHA or mCaptcha for PoW; tianai-captcha/AJ-Captcha for behavior CAPTCHA |

## License Notes

Review licenses before copying code or embedding a project:

- Apache-2.0/MIT/MPL-style projects are usually easier to integrate, but still require preserving notices and following license terms.
- AGPL projects may require source disclosure obligations when modified and offered as network services.
- Some projects are open-core: community edition features and enterprise features may differ.

Use these projects primarily as architecture references unless the license and operational model fit the product.
