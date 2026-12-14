"""
Text Variant Pools, Content Recipes & Deterministic Campaign Planning Router.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.database import db
from backend.recipes import (
    validate_recipe_against_pools,
    generate_recipient_plan,
)
from backend.providers.whatsapp_web import WhatsAppWebProvider
from backend.providers.telegram_bot import TelegramBotProvider
from backend.providers.whatsapp_cloud import WhatsAppCloudProvider

router = APIRouter(prefix="/api", tags=["Recipes & Content"])


def _get_provider(provider_id: str):
    pid = (provider_id or "whatsapp_web").lower()
    if pid == "telegram_bot":
        return TelegramBotProvider()
    if pid == "whatsapp_cloud":
        return WhatsAppCloudProvider()
    return WhatsAppWebProvider()


def _load_pools():
    media_rows = db.get_media_assets() if hasattr(db, "get_media_assets") else []
    media_pools: Dict[str, List[Dict[str, Any]]] = {}
    for m in media_rows:
        pool = m.get("pool_name") or "default"
        media_pools.setdefault(pool, []).append(m)
        media_pools.setdefault("__all__", []).append(m)

    text_rows = db.list_text_pools()
    text_pools: Dict[str, List[Dict[str, Any]]] = {}
    for tp in text_rows:
        text_pools[tp["name"]] = tp.get("variants", [])
    return media_pools, text_pools


class TextPoolCreate(BaseModel):
    name: str
    description: str = ""
    variants: List[str] = Field(default_factory=list)


class TextVariantAdd(BaseModel):
    content: str


class RecipeSaveRequest(BaseModel):
    id: Optional[int] = None
    name: str
    description: str = ""
    rules: List[Dict[str, Any]]
    provider_id: str = "whatsapp_web"


class RecipePreviewRequest(BaseModel):
    rules: List[Dict[str, Any]]
    provider_id: str = "whatsapp_web"
    campaign_seed: int = 42
    sample_limit: int = 3


class DryRunPlanRequest(BaseModel):
    campaign_id: Optional[int] = None
    provider_id: str = "whatsapp_web"
    recipe_id: int
    contact_ids: List[int] = Field(default_factory=list)
    campaign_seed: int = 42
    persist: bool = False


# --- Text Variant Pools ---

@router.get("/text-pools")
def list_text_pools():
    return {"pools": db.list_text_pools()}


@router.post("/text-pools")
def create_text_pool(payload: TextPoolCreate):
    try:
        pool = db.create_text_pool(payload.name, payload.description, payload.variants)
        return {"success": True, "pool": pool}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/text-pools/{pool_id}/variants")
def add_text_variant(pool_id: int, payload: TextVariantAdd):
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="Variant content cannot be empty.")
    v = db.add_text_pool_variant(pool_id, payload.content)
    return {"success": True, "variant": v}


@router.delete("/text-pools/variants/{variant_id}")
def delete_text_variant(variant_id: int):
    ok = db.delete_text_pool_variant(variant_id)
    return {"success": ok}


@router.delete("/text-pools/{pool_id}")
def delete_text_pool(pool_id: int):
    ok = db.delete_text_pool(pool_id)
    return {"success": ok}


# --- Content Recipes ---

@router.get("/recipes")
def list_recipes():
    return {"recipes": db.list_recipes()}


@router.post("/recipes")
def save_recipe(payload: RecipeSaveRequest):
    media_pools, text_pools = _load_pools()
    provider = _get_provider(payload.provider_id)
    val = validate_recipe_against_pools(payload.rules, media_pools, text_pools, provider=provider)
    if not val.valid:
        raise HTTPException(status_code=400, detail={"code": val.code, "message": val.reason})
    recipe = db.save_recipe(payload.name, payload.rules, payload.description, recipe_id=payload.id)
    return {"success": True, "recipe": recipe}


@router.delete("/recipes/{recipe_id}")
def delete_recipe(recipe_id: int):
    return {"success": db.delete_recipe(recipe_id)}


@router.post("/recipes/preview")
def preview_recipe(payload: RecipePreviewRequest):
    media_pools, text_pools = _load_pools()
    provider = _get_provider(payload.provider_id)
    val = validate_recipe_against_pools(payload.rules, media_pools, text_pools, provider=provider)
    if not val.valid:
        return {"valid": False, "code": val.code, "reason": val.reason, "previews": []}

    contacts = db.get_contacts(limit=payload.sample_limit)
    if not contacts:
        contacts = [{"id": 1, "name": "Sample Contact", "phone": "14155550101", "group_name": "Default"}]

    previews = []
    for c in contacts[: payload.sample_limit]:
        comps = generate_recipient_plan(payload.campaign_seed, 1, payload.rules, c, media_pools, text_pools)
        previews.append({"contact_name": c.get("name"), "phone": c.get("phone"), "components": comps})

    return {"valid": True, "previews": previews}


@router.post("/recipes/dry-run")
def dry_run_campaign(payload: DryRunPlanRequest):
    recipe = db.get_recipe(payload.recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    media_pools, text_pools = _load_pools()
    provider = _get_provider(payload.provider_id)
    val = validate_recipe_against_pools(recipe["rules"], media_pools, text_pools, provider=provider)
    if not val.valid:
        raise HTTPException(status_code=400, detail={"code": val.code, "message": val.reason})

    all_contacts = db.get_contacts(limit=5000)
    selected = [c for c in all_contacts if not payload.contact_ids or c["id"] in payload.contact_ids]

    eligible, excluded = [], []
    for c in selected:
        r_val = provider.validate_recipient(c)
        if not r_val.valid:
            excluded.append({"contact_id": c.get("id"), "name": c.get("name"), "reason": r_val.reason, "code": r_val.code})
            continue
        comps = generate_recipient_plan(
            payload.campaign_seed, recipe.get("version", 1), recipe["rules"], c, media_pools, text_pools
        )
        if payload.persist and payload.campaign_id:
            db.save_recipient_plan(
                campaign_id=payload.campaign_id,
                contact_id=c.get("id"),
                phone=c.get("phone") or c.get("telegram_chat_id") or "",
                provider_id=provider.provider_id,
                recipe_id=recipe["id"],
                recipe_version=recipe.get("version", 1),
                plan_seed=str(payload.campaign_seed),
                components=comps,
            )
        eligible.append({"contact_id": c.get("id"), "name": c.get("name"), "phone": c.get("phone"), "components": comps})

    return {
        "dry_run": True,
        "provider_id": provider.provider_id,
        "recipe_id": recipe["id"],
        "eligible_count": len(eligible),
        "excluded_count": len(excluded),
        "eligible": eligible[:20],
        "excluded": excluded[:20],
    }
