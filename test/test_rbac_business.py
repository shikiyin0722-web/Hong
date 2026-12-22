"""业务模块 RBAC 单元测试：agent / model+provider / prompt / knowledge / tool。

覆盖每一类：
- viewer 写各模块 → 40301（缺业务写权限码）
- operator 改「他人创建」资源 → 40302；改「自己创建」→ 200
- 公共资源 created_by IS NULL 有写权限码即可写 → 200（不触发 40302）
- 业务资源删除写审计（module=资源模块, action=delete）
- publish/retrieval-test 等实例写操作的 40302
"""
import pytest

from test.conftest import assert_biz, assert_ok, auth_header, make_user, make_role

from src.modules.agent.model import Agent
from src.modules.model.model import LLMModel
from src.modules.provider.model import ModelProvider
from src.modules.prompt.model import Prompt
from src.modules.knowledge.model import KnowledgeBase
from src.modules.tool.model import Tool
from src.modules.audit.model import AuditLog
from sqlalchemy import select


# --------------------------------- 构造辅助 ---------------------------------

async def _agent(session, name, created_by):
    a = Agent(name=name, type="conversation", created_by=created_by, status="draft", version="v0.1")
    session.add(a)
    await session.flush()
    await session.refresh(a)
    return a


async def _provider(session, name):
    p = ModelProvider(name=name, type="openai", endpoint="http://x", status="disconnected")
    session.add(p)
    await session.flush()
    await session.refresh(p)
    return p


async def _model(session, name, provider_id, created_by):
    m = LLMModel(name=name, model_id=f"mid-{name}", provider_id=provider_id, created_by=created_by)
    session.add(m)
    await session.flush()
    await session.refresh(m)
    return m


async def _prompt(session, name, created_by):
    p = Prompt(name=name, content="hello", created_by=created_by)
    session.add(p)
    await session.flush()
    await session.refresh(p)
    return p


async def _kb(session, name, created_by):
    k = KnowledgeBase(name=name, created_by=created_by)
    session.add(k)
    await session.flush()
    await session.refresh(k)
    return k


async def _tool(session, name, created_by):
    t = Tool(name=name, type="builtin", created_by=created_by, status="disabled")
    session.add(t)
    await session.flush()
    await session.refresh(t)
    return t


# ================================ Agent ================================

@pytest.mark.asyncio
async def test_viewer_create_agent_40301(client, seed):
    r = await client.post("/api/v1/agents", headers=auth_header(seed["viewer"]),
                          json={"name": "x", "type": "conversation"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_create_agent_sets_owner(client, seed):
    r = await client.post("/api/v1/agents", headers=auth_header(seed["operator"]),
                          json={"name": "my-agent", "type": "conversation"})
    data = assert_ok(r)
    assert data["created_by"] == seed["operator"].id


@pytest.mark.asyncio
async def test_operator_edit_others_agent_40302(client, session, seed):
    a = await _agent(session, "admin-agent", created_by=seed["admin"].id)
    await session.commit()
    r = await client.put(f"/api/v1/agents/{a.id}", headers=auth_header(seed["operator"]),
                        json={"name": "hijack"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_edit_own_agent_ok(client, session, seed):
    a = await _agent(session, "op-agent", created_by=seed["operator"].id)
    await session.commit()
    r = await client.put(f"/api/v1/agents/{a.id}", headers=auth_header(seed["operator"]),
                        json={"name": "renamed"})
    data = assert_ok(r)
    assert data["name"] == "renamed"


@pytest.mark.asyncio
async def test_operator_edit_public_agent_ok(client, session, seed):
    """公共资源 created_by IS NULL：有 agent:edit 即可写 → 200。"""
    a = await _agent(session, "public-agent", created_by=None)
    await session.commit()
    r = await client.put(f"/api/v1/agents/{a.id}", headers=auth_header(seed["operator"]),
                        json={"name": "edited-public"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_publish_40301(client, session, seed):
    """operator 无 agent:publish → 40301（即使资源属自己）。"""
    a = await _agent(session, "op-pub", created_by=seed["operator"].id)
    await session.commit()
    r = await client.post(f"/api/v1/agents/{a.id}/publish", headers=auth_header(seed["operator"]),
                         json={"changelog": "x"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_delete_agent_writes_audit(client, session, seed):
    a = await _agent(session, "del-agent", created_by=seed["admin"].id)
    await session.commit()
    r = await client.delete(f"/api/v1/agents/{a.id}", headers=auth_header(seed["admin"]))
    assert_ok(r)
    logs = (await session.execute(
        select(AuditLog).where(AuditLog.module == "agent", AuditLog.action == "delete")
    )).scalars().all()
    assert any(l.target_id == a.id for l in logs)


# ================================ Model / Provider ================================

@pytest.mark.asyncio
async def test_viewer_create_model_40301(client, seed):
    r = await client.post("/api/v1/models", headers=auth_header(seed["viewer"]),
                         json={"name": "m", "model_id": "gpt-x", "provider_id": 1})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_create_model_sets_owner(client, session, seed):
    await _provider(session, "prov1")
    await session.commit()
    from sqlalchemy import select as sel
    pid = (await session.execute(sel(ModelProvider.id).where(ModelProvider.name == "prov1"))).scalar_one()
    r = await client.post("/api/v1/models", headers=auth_header(seed["operator"]),
                         json={"name": "m1", "model_id": "mid-op", "provider_id": pid})
    data = assert_ok(r)
    assert data["model_id"] == "mid-op"


@pytest.mark.asyncio
async def test_operator_edit_others_model_40302(client, session, seed):
    prov = await _provider(session, "prov2")
    m = await _model(session, "adm-model", prov.id, created_by=seed["admin"].id)
    await session.commit()
    r = await client.put(f"/api/v1/models/{m.id}", headers=auth_header(seed["operator"]),
                        json={"name": "hijack"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_edit_own_model_ok(client, session, seed):
    prov = await _provider(session, "prov3")
    m = await _model(session, "op-model", prov.id, created_by=seed["operator"].id)
    await session.commit()
    r = await client.put(f"/api/v1/models/{m.id}", headers=auth_header(seed["operator"]),
                        json={"name": "renamed"})
    data = assert_ok(r)
    assert data["name"] == "renamed"


@pytest.mark.asyncio
async def test_operator_edit_public_model_ok(client, session, seed):
    prov = await _provider(session, "prov4")
    m = await _model(session, "pub-model", prov.id, created_by=None)
    await session.commit()
    r = await client.put(f"/api/v1/models/{m.id}", headers=auth_header(seed["operator"]),
                        json={"name": "edited"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_create_provider_ok(client, seed):
    """provider 归 model 模块，operator 有 model:create → 可创建 → 200。"""
    r = await client.post("/api/v1/providers", headers=auth_header(seed["operator"]),
                         json={"name": "p-op", "type": "openai", "endpoint": "http://e"})
    data = assert_ok(r)
    assert data["name"] == "p-op"


@pytest.mark.asyncio
async def test_viewer_create_provider_40301(client, seed):
    r = await client.post("/api/v1/providers", headers=auth_header(seed["viewer"]),
                         json={"name": "p-v", "type": "openai", "endpoint": "http://e"})
    assert_biz(r, 40301)


# ================================ Prompt ================================

@pytest.mark.asyncio
async def test_viewer_create_prompt_40301(client, seed):
    r = await client.post("/api/v1/prompts", headers=auth_header(seed["viewer"]),
                         json={"name": "p", "content": "hi"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_create_prompt_sets_owner(client, seed):
    r = await client.post("/api/v1/prompts", headers=auth_header(seed["operator"]),
                         json={"name": "p-op", "content": "hi"})
    data = assert_ok(r)
    assert data["created_by"] == seed["operator"].id


@pytest.mark.asyncio
async def test_operator_edit_others_prompt_40302(client, session, seed):
    p = await _prompt(session, "adm-prompt", created_by=seed["admin"].id)
    await session.commit()
    r = await client.put(f"/api/v1/prompts/{p.id}", headers=auth_header(seed["operator"]),
                        json={"name": "hijack"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_edit_own_prompt_ok(client, session, seed):
    p = await _prompt(session, "op-prompt", created_by=seed["operator"].id)
    await session.commit()
    r = await client.put(f"/api/v1/prompts/{p.id}", headers=auth_header(seed["operator"]),
                        json={"name": "renamed"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_edit_public_prompt_ok(client, session, seed):
    p = await _prompt(session, "pub-prompt", created_by=None)
    await session.commit()
    r = await client.put(f"/api/v1/prompts/{p.id}", headers=auth_header(seed["operator"]),
                        json={"name": "edited"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_publisher_publish_others_prompt_40302(client, session, seed):
    """持 prompt:publish（无 edit）的用户发布会话属他人的 prompt → 40302。"""
    role = await make_role(session, "publisher", "发布者", permission_codes=["prompt:list", "prompt:publish"])
    publisher = await make_user(session, "publisher_u", roles=[role])
    p = await _prompt(session, "adm-prompt2", created_by=seed["admin"].id)
    await session.commit()
    r = await client.post(f"/api/v1/prompts/{p.id}/publish", headers=auth_header(publisher),
                         json={"changelog": "x"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_admin_delete_prompt_writes_audit(client, session, seed):
    p = await _prompt(session, "del-prompt", created_by=seed["admin"].id)
    await session.commit()
    r = await client.delete(f"/api/v1/prompts/{p.id}", headers=auth_header(seed["admin"]))
    assert_ok(r)
    logs = (await session.execute(
        select(AuditLog).where(AuditLog.module == "prompt", AuditLog.action == "delete")
    )).scalars().all()
    assert any(l.target_id == p.id for l in logs)


# ================================ Knowledge ================================

@pytest.mark.asyncio
async def test_viewer_create_kb_40301(client, seed):
    r = await client.post("/api/v1/knowledge-bases", headers=auth_header(seed["viewer"]),
                         json={"name": "kb"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_create_kb_sets_owner(client, seed):
    r = await client.post("/api/v1/knowledge-bases", headers=auth_header(seed["operator"]),
                         json={"name": "kb-op"})
    data = assert_ok(r)
    assert data["created_by"] == seed["operator"].id


@pytest.mark.asyncio
async def test_operator_edit_others_kb_40302(client, session, seed):
    kb = await _kb(session, "adm-kb", created_by=seed["admin"].id)
    await session.commit()
    r = await client.put(f"/api/v1/knowledge-bases/{kb.id}", headers=auth_header(seed["operator"]),
                        json={"name": "hijack"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_edit_own_kb_ok(client, session, seed):
    kb = await _kb(session, "op-kb", created_by=seed["operator"].id)
    await session.commit()
    r = await client.put(f"/api/v1/knowledge-bases/{kb.id}", headers=auth_header(seed["operator"]),
                        json={"name": "renamed"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_edit_public_kb_ok(client, session, seed):
    kb = await _kb(session, "pub-kb", created_by=None)
    await session.commit()
    r = await client.put(f"/api/v1/knowledge-bases/{kb.id}", headers=auth_header(seed["operator"]),
                        json={"name": "edited"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_retrieval_test_others_kb_40302(client, session, seed):
    """operator 有 knowledge:test，但对他人 kb 做检索测试 → 40302。"""
    kb = await _kb(session, "adm-kb2", created_by=seed["admin"].id)
    await session.commit()
    r = await client.post(f"/api/v1/knowledge-bases/{kb.id}/retrieval-test",
                         headers=auth_header(seed["operator"]), json={"query": "hi"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_retrieval_test_own_kb_ok(client, session, seed):
    kb = await _kb(session, "op-kb2", created_by=seed["operator"].id)
    await session.commit()
    r = await client.post(f"/api/v1/knowledge-bases/{kb.id}/retrieval-test",
                         headers=auth_header(seed["operator"]), json={"query": "hi"})
    assert_ok(r)  # 服务层返回 None，data=None


# ================================ Tool ================================

@pytest.mark.asyncio
async def test_viewer_create_tool_40301(client, seed):
    r = await client.post("/api/v1/tools", headers=auth_header(seed["viewer"]),
                         json={"name": "t", "type": "builtin"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_create_tool_sets_owner(client, seed):
    r = await client.post("/api/v1/tools", headers=auth_header(seed["operator"]),
                         json={"name": "t-op", "type": "builtin"})
    data = assert_ok(r)
    assert data["created_by"] == seed["operator"].id


@pytest.mark.asyncio
async def test_operator_edit_others_tool_40302(client, session, seed):
    t = await _tool(session, "adm-tool", created_by=seed["admin"].id)
    await session.commit()
    r = await client.put(f"/api/v1/tools/{t.id}", headers=auth_header(seed["operator"]),
                        json={"name": "hijack"})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_edit_own_tool_ok(client, session, seed):
    t = await _tool(session, "op-tool", created_by=seed["operator"].id)
    await session.commit()
    r = await client.put(f"/api/v1/tools/{t.id}", headers=auth_header(seed["operator"]),
                        json={"name": "renamed"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_edit_public_tool_ok(client, session, seed):
    t = await _tool(session, "pub-tool", created_by=None)
    await session.commit()
    r = await client.put(f"/api/v1/tools/{t.id}", headers=auth_header(seed["operator"]),
                        json={"name": "edited"})
    assert_ok(r)


@pytest.mark.asyncio
async def test_operator_test_others_tool_40302(client, session, seed):
    t = await _tool(session, "adm-tool2", created_by=seed["admin"].id)
    await session.commit()
    r = await client.post(f"/api/v1/tools/{t.id}/test", headers=auth_header(seed["operator"]),
                         json={"input": {}})
    assert_biz(r, 40302)


@pytest.mark.asyncio
async def test_operator_test_own_tool_ok(client, session, seed):
    t = await _tool(session, "op-tool2", created_by=seed["operator"].id)
    await session.commit()
    r = await client.post(f"/api/v1/tools/{t.id}/test", headers=auth_header(seed["operator"]),
                         json={"input": {"q": 1}})
    data = assert_ok(r)
    assert data["success"] is True


@pytest.mark.asyncio
async def test_viewer_read_agents_ok(client, seed):
    """读放开：viewer 有 agent:list → GET /agents 200，可见全部资源。"""
    r = await client.get("/api/v1/agents", headers=auth_header(seed["viewer"]))
    assert_ok(r)


# ================================ publish 归属正例 ================================

@pytest.mark.asyncio
async def test_agent_publish_own_ok(client, session, seed):
    """持 agent:publish 且拥有 agent → 发布 200（正例，对照 40302 反例）。"""
    role = await make_role(session, "agent_pub", "Agent发布", permission_codes=["agent:list", "agent:edit", "agent:publish"])
    owner = await make_user(session, "agent_pub_owner", roles=[role])
    a = await _agent(session, "own-pub-agent", created_by=owner.id)
    await session.commit()
    r = await client.post(f"/api/v1/agents/{a.id}/publish", headers=auth_header(owner), json={"changelog": "v"})
    data = assert_ok(r)
    assert data["version"] == "v0.2"


@pytest.mark.asyncio
async def test_prompt_publish_own_ok(client, session, seed):
    """持 prompt:publish 且拥有 prompt → 发布 200。"""
    role = await make_role(session, "prompt_pub", "Prompt发布", permission_codes=["prompt:list", "prompt:publish"])
    owner = await make_user(session, "prompt_pub_owner", roles=[role])
    p = await _prompt(session, "own-pub-prompt", created_by=owner.id)
    await session.commit()
    r = await client.post(f"/api/v1/prompts/{p.id}/publish", headers=auth_header(owner), json={"changelog": "v"})
    data = assert_ok(r)
    assert data["version"] == "v0.2"


# ================================ 详情 / 版本 读接口 ================================

@pytest.mark.asyncio
async def test_read_detail_and_versions_endpoints_ok(client, session, seed):
    """各模块详情与版本列表：仅需 <m>:list，viewer → 200。"""
    prov = await _provider(session, "prov-detail")
    await session.flush()
    a = await _agent(session, "det-agent", created_by=seed["admin"].id)
    m = await _model(session, "det-model", prov.id, created_by=seed["admin"].id)
    p = await _prompt(session, "det-prompt", created_by=seed["admin"].id)
    kb = await _kb(session, "det-kb", created_by=seed["admin"].id)
    t = await _tool(session, "det-tool", created_by=seed["admin"].id)
    await session.commit()

    h = auth_header(seed["viewer"])
    for path in [
        f"/api/v1/agents/{a.id}",
        f"/api/v1/agents/{a.id}/versions",
        f"/api/v1/providers/{prov.id}",
        f"/api/v1/models/{m.id}",
        f"/api/v1/prompts/{p.id}",
        f"/api/v1/prompts/{p.id}/versions",
        f"/api/v1/knowledge-bases/{kb.id}",
        f"/api/v1/knowledge-bases/{kb.id}/documents",
        f"/api/v1/knowledge-bases/{kb.id}/segments",
        f"/api/v1/knowledge-bases/{kb.id}/documents/1/segments",
        f"/api/v1/tools/{t.id}",
    ]:
        r = await client.get(path, headers=h)
        assert r.status_code == 200, f"{path} -> {r.status_code} {r.text[:120]}"
        assert r.json()["code"] == 200, f"{path} -> {r.text[:120]}"
