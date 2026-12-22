"""全 API 鉴权矩阵（数据驱动）——逐 API 覆盖鉴权层。

以 (方法, 路径, body) 参数化，对「逐 API 鉴权标注表」中所有写接口统一验证：
  1) 匿名访问 → 401（oauth2 缺 token 时 HTTP 401 detail；非法 token 时业务 code=401）
  2) 已登录但缺权限码（viewer，仅 list 码）→ 40301
并对所有「列表类」读接口验证 viewer（有 <m>:list）→ 200（读放开）。

说明：鉴权依赖先于请求体校验执行（已实证），故写接口用占位 body / 不存在的 id
即可稳定触发 401/40301，无需构造真实资源。逐资源的归属(40302)/放行(200) 深度
用例见 test_rbac_business.py。
"""
import pytest

from test.conftest import assert_biz, assert_ok, assert_unauthorized, auth_header

# 所有写接口（需要权限码）——(用例 id, method, path, json body 或 None)
WRITE_ENDPOINTS = [
    # users
    ("users_create", "POST", "/api/v1/users", {"username": "zz", "email": "zz@t.com", "password": "password123"}),
    ("users_assign_roles", "PUT", "/api/v1/users/1/roles", {"role_ids": []}),
    ("users_delete", "DELETE", "/api/v1/users/1", None),
    # roles
    ("roles_create", "POST", "/api/v1/roles", {"code": "x", "name": "x"}),
    ("roles_update", "PUT", "/api/v1/roles/1", {"name": "x"}),
    ("roles_delete", "DELETE", "/api/v1/roles/1", None),
    ("roles_assign_perms", "PUT", "/api/v1/roles/1/permissions", {"permission_ids": []}),
    # permissions
    ("perms_create", "POST", "/api/v1/permissions", {"code": "x:y", "name": "x"}),
    ("perms_update", "PUT", "/api/v1/permissions/1", {"name": "x"}),
    ("perms_delete", "DELETE", "/api/v1/permissions/1", None),
    # providers
    ("providers_create", "POST", "/api/v1/providers", {"name": "p", "type": "openai", "endpoint": "http://e"}),
    ("providers_update", "PUT", "/api/v1/providers/1", {"name": "p"}),
    ("providers_delete", "DELETE", "/api/v1/providers/1", None),
    ("providers_test", "POST", "/api/v1/providers/1/test", None),
    # models
    ("models_create", "POST", "/api/v1/models", {"name": "m", "model_id": "mid", "provider_id": 1}),
    ("models_update", "PUT", "/api/v1/models/1", {"name": "m"}),
    ("models_delete", "DELETE", "/api/v1/models/1", None),
    # prompts
    ("prompts_create", "POST", "/api/v1/prompts", {"name": "p", "content": "c"}),
    ("prompts_update", "PUT", "/api/v1/prompts/1", {"name": "p"}),
    ("prompts_delete", "DELETE", "/api/v1/prompts/1", None),
    ("prompts_publish", "POST", "/api/v1/prompts/1/publish", {"changelog": "x"}),
    ("prompts_rollback", "POST", "/api/v1/prompts/1/rollback", {"version_id": 1}),
    # knowledge
    ("kb_create", "POST", "/api/v1/knowledge-bases", {"name": "kb"}),
    ("kb_update", "PUT", "/api/v1/knowledge-bases/1", {"name": "kb"}),
    ("kb_config", "PUT", "/api/v1/knowledge-bases/1/config", {"top_k": 5}),
    ("kb_delete", "DELETE", "/api/v1/knowledge-bases/1", None),
    ("kb_doc_delete", "DELETE", "/api/v1/knowledge-bases/1/documents/1", None),
    ("kb_doc_retry", "POST", "/api/v1/knowledge-bases/1/documents/1/retry", None),
    ("kb_seg_update", "PUT", "/api/v1/knowledge-bases/1/segments/1", {"content": "x"}),
    ("kb_seg_delete", "DELETE", "/api/v1/knowledge-bases/1/segments/1", None),
    ("kb_retrieval_test", "POST", "/api/v1/knowledge-bases/1/retrieval-test", {"query": "x"}),
    # tools
    ("tools_create", "POST", "/api/v1/tools", {"name": "t", "type": "builtin"}),
    ("tools_update", "PUT", "/api/v1/tools/1", {"name": "t"}),
    ("tools_delete", "DELETE", "/api/v1/tools/1", None),
    ("tools_enable", "POST", "/api/v1/tools/1/enable", None),
    ("tools_disable", "POST", "/api/v1/tools/1/disable", None),
    ("tools_test", "POST", "/api/v1/tools/1/test", {"input": {}}),
    # agents
    ("agents_create", "POST", "/api/v1/agents", {"name": "a", "type": "conversation"}),
    ("agents_update", "PUT", "/api/v1/agents/1", {"name": "a"}),
    ("agents_delete", "DELETE", "/api/v1/agents/1", None),
    ("agents_start", "POST", "/api/v1/agents/1/start", None),
    ("agents_stop", "POST", "/api/v1/agents/1/stop", None),
    ("agents_publish", "POST", "/api/v1/agents/1/publish", {"changelog": "x"}),
    ("agents_rollback", "POST", "/api/v1/agents/1/rollback", {"version_id": 1}),
]

# 列表类读接口（viewer 拥有对应 <m>:list）——登录即可 200
READ_LIST_ENDPOINTS = [
    ("users_list", "/api/v1/users"),
    ("users_search", "/api/v1/users/search"),
    ("roles_search", "/api/v1/roles/search"),
    ("roles_list", "/api/v1/roles/"),
    ("perms_search", "/api/v1/permissions/search"),
    ("perms_list", "/api/v1/permissions/"),
    ("providers_list", "/api/v1/providers"),
    ("models_list", "/api/v1/models"),
    ("prompts_list", "/api/v1/prompts"),
    ("kb_list", "/api/v1/knowledge-bases"),
    ("tools_list", "/api/v1/tools"),
    ("agents_list", "/api/v1/agents"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("cid,method,path,body", WRITE_ENDPOINTS, ids=[e[0] for e in WRITE_ENDPOINTS])
async def test_anonymous_write_401(client, seed, cid, method, path, body):
    kw = {} if body is None else {"json": body}
    r = await client.request(method, path, **kw)
    assert_unauthorized(r)


@pytest.mark.asyncio
@pytest.mark.parametrize("cid,method,path,body", WRITE_ENDPOINTS, ids=[e[0] for e in WRITE_ENDPOINTS])
async def test_viewer_write_40301(client, seed, cid, method, path, body):
    kw = {} if body is None else {"json": body}
    r = await client.request(method, path, headers=auth_header(seed["viewer"]), **kw)
    assert_biz(r, 40301)


@pytest.mark.asyncio
@pytest.mark.parametrize("cid,path", READ_LIST_ENDPOINTS, ids=[e[0] for e in READ_LIST_ENDPOINTS])
async def test_viewer_read_list_ok(client, seed, cid, path):
    r = await client.get(path, headers=auth_header(seed["viewer"]))
    assert_ok(r)


@pytest.mark.asyncio
async def test_upload_document_viewer_40301(client, seed):
    """multipart 上传文档：viewer 无 knowledge:edit → 40301。"""
    r = await client.post(
        "/api/v1/knowledge-bases/1/documents",
        headers=auth_header(seed["viewer"]),
        files={"file": ("a.txt", b"hello", "text/plain")},
    )
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_upload_document_anonymous_401(client, seed):
    r = await client.post(
        "/api/v1/knowledge-bases/1/documents",
        files={"file": ("a.txt", b"hello", "text/plain")},
    )
    assert_unauthorized(r)
