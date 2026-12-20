import os
from typing import List, Optional
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pocketflow import Node
from pydantic import BaseModel, Field

from db import log_food_entry, get_today_totals

load_dotenv()


class FoodItemEstimate(BaseModel):
    food_name: str = Field(description="snake_case name of the food item")
    weight_g: float = Field(description="weight of the food item in grams")
    total_calories: float = Field(description="total calories in the food item")
    total_protein: float = Field(description="total protein in the food item")
    total_carbs: float = Field(description="total carbohydrates in the food item")
    total_fats: float = Field(description="total fats in the food item")
    total_fiber: float = Field(description="total fiber in the food item")


class MealAnalysis(BaseModel):
    items: List[FoodItemEstimate]
    notes: str = Field(description="short notes about the meal or cooking oil")


# Node 1: analyze meal via gemini (vision or text)
class AnalyzeMealNode(Node):
    def prep(self, shared):
        return {
            "text": shared.get("user_text", ""),
            "image_path": shared.get("user_image_path", ""),
        }

    def exec(self, prep_result):
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        prompt = f"""
        Analyze this meal and estimate weight (in grams) and nutritional content (calories, protein, carbs, fats, fiber) for each food item.
        User note/description: {prep_result['text']}
        Estimate macros accurately for every food item shown or described."""
        contents = [prompt]
        if prep_result["image_path"]:
            with open(prep_result["image_path"], "rb") as f:
                img_bytes = f.read()
            mime = (
                "image/png"
                if prep_result["image_path"].lower().endswith(".png")
                else "image/jpeg"
            )
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=MealAnalysis,
                temperature=0.1,
            ),
        )
        return MealAnalysis.model_validate_json(response.text)

    def post(self, shared, prep_result, exec_res):
        shared["analysis"] = exec_res
        return "default"


# Node 2: Save to SQLite per user and calculate remaining targets
class LogAndReply(Node):
    def prep(self, shared):
        return {
            "user_id": shared["user_id"],
            "analysis": shared["analysis"],
            "targets": shared.get(
                "targets", {"calories": 1800, "protein": 95.0, "fiber": 30.0}
            ),
        }

    def exec(self, prep_res):
        user_id = prep_res["user_id"]
        analysis: MealAnalysis = prep_res["analysis"]
        targets = prep_res["targets"]
        lines = []

        for item in analysis.items:
            log_food_entry(
                user_id=user_id,
                food_name=item.food_name,
                weight_g=item.weight_g,
                total_calories=item.total_calories,
                total_protein=item.total_protein,
                total_carbs=item.total_carbs,
                total_fats=item.total_fats,
                total_fiber=item.total_fiber,
            )
            lines.append(
                f"- {item.food_name} (~{item.weight_g:.0f}g): "
                f"{item.total_calories:.0f} kcal | {item.total_protein:.1f}g P | "
                f"{item.total_carbs:.1f}g C | {item.total_fats:.1f}g F | {item.total_fiber:.1f}g Fiber"
            )

        tot_cal, tot_prot, tot_carbs, tot_fat, tot_fib = get_today_totals(user_id)
        rem_cal = max(0.0, targets["calories"] - tot_cal)
        rem_prot = max(0.0, targets["protein"] - tot_prot)
        rem_fib = max(0.0, targets["fiber"] - tot_fib)

        reply = (
            "Logged your meal:\n"
            + "\n".join(lines)
            + f"\n\nNote: {analysis.notes}"
            + f"\nToday's Total: {tot_cal:.0f} kcal | {tot_prot:.1f}g P | {tot_carbs:.1f}g C | {tot_fat:.1f}g F | {tot_fib:.1f}g Fiber"
            + f"\nRemaining: {rem_cal:.0f} kcal | {rem_prot:.1f}g protein | {rem_fib:.1f}g fiber"
        )
        return reply

    def post(self, shared, prep_res, exec_res):
        shared["reply"] = exec_res
        return "default"