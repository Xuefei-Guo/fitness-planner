"""MCP Server: 营养数据库工具 (基于 Open Food Facts API)"""
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Nutrition Server")

OPENFOODFACTS_URL = "https://world.openfoodfacts.org/cgi/search.pl"


@mcp.tool()
async def search_food_nutrition(food_name: str, limit: int = 5) -> list[dict]:
    """搜索食物营养信息（每100g）"""
    params = {
        "search_terms": food_name,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": limit,
        "fields": "product_name,nutriments,serving_size",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(OPENFOODFACTS_URL, params=params)
        data = resp.json()

    results = []
    for p in data.get("products", []):
        n = p.get("nutriments", {})
        results.append({
            "name": p.get("product_name", food_name),
            "calories_per_100g": round(n.get("energy-kcal_100g", 0), 1),
            "protein_per_100g": round(n.get("proteins_100g", 0), 1),
            "carbs_per_100g": round(n.get("carbohydrates_100g", 0), 1),
            "fat_per_100g": round(n.get("fat_100g", 0), 1),
            "fiber_per_100g": round(n.get("fiber_100g", 0), 1),
        })
    return results if results else _fallback_nutrition(food_name)


@mcp.tool()
def calculate_meal_macros(foods: list[dict]) -> dict:
    """
    计算一餐的总营养素。
    foods: [{"name": "鸡胸肉", "amount_g": 150, "calories_per_100g": 165,
              "protein_per_100g": 31, "carbs_per_100g": 0, "fat_per_100g": 3.6}]
    """
    total = {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}
    breakdown = []
    for f in foods:
        ratio = f["amount_g"] / 100
        item = {
            "name": f["name"],
            "amount_g": f["amount_g"],
            "calories": round(f["calories_per_100g"] * ratio, 1),
            "protein_g": round(f["protein_per_100g"] * ratio, 1),
            "carbs_g": round(f["carbs_per_100g"] * ratio, 1),
            "fat_g": round(f["fat_per_100g"] * ratio, 1),
        }
        breakdown.append(item)
        for key in ["calories", "protein_g", "carbs_g", "fat_g"]:
            total[key] += item[key]
    total = {k: round(v, 1) for k, v in total.items()}
    return {"total": total, "breakdown": breakdown}


@mcp.tool()
def suggest_meal_plan(
    daily_calories: int,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    goal: str = "maintain",
) -> dict:
    """生成每日餐食建议（早/午/晚/加餐）"""
    meals = {
        "breakfast": {
            "ratio": 0.25,
            "suggestions": ["燕麦粥 + 鸡蛋 + 牛奶", "全麦面包 + 希腊酸奶 + 水果"],
        },
        "lunch": {
            "ratio": 0.35,
            "suggestions": ["鸡胸肉 + 糙米 + 蔬菜", "三文鱼 + 藜麦 + 沙拉"],
        },
        "dinner": {
            "ratio": 0.30,
            "suggestions": ["牛肉 + 红薯 + 绿色蔬菜", "豆腐 + 糙米 + 蒸蔬菜"],
        },
        "snack": {
            "ratio": 0.10,
            "suggestions": ["蛋白粉 + 香蕉", "坚果 + 苹果", "希腊酸奶"],
        },
    }
    plan = {}
    for meal, info in meals.items():
        r = info["ratio"]
        plan[meal] = {
            "calories": round(daily_calories * r),
            "protein_g": round(protein_g * r, 1),
            "carbs_g": round(carbs_g * r, 1),
            "fat_g": round(fat_g * r, 1),
            "suggestions": info["suggestions"],
        }
    return plan


def _fallback_nutrition(food_name: str) -> list[dict]:
    """API 失败时的常用食物兜底数据"""
    fallback = {
        "鸡胸肉": dict(calories_per_100g=165, protein_per_100g=31, carbs_per_100g=0, fat_per_100g=3.6),
        "米饭": dict(calories_per_100g=130, protein_per_100g=2.7, carbs_per_100g=28, fat_per_100g=0.3),
        "鸡蛋": dict(calories_per_100g=155, protein_per_100g=13, carbs_per_100g=1.1, fat_per_100g=11),
        "牛奶": dict(calories_per_100g=61, protein_per_100g=3.2, carbs_per_100g=4.8, fat_per_100g=3.3),
        "燕麦": dict(calories_per_100g=389, protein_per_100g=17, carbs_per_100g=66, fat_per_100g=7),
    }
    for key, val in fallback.items():
        if key in food_name or food_name in key:
            return [{"name": key, "fiber_per_100g": 0, **val}]
    return [{"name": food_name, "calories_per_100g": 0, "protein_per_100g": 0,
             "carbs_per_100g": 0, "fat_per_100g": 0, "fiber_per_100g": 0}]


if __name__ == "__main__":
    mcp.run()
