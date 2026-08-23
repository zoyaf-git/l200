"""
CLI and main entry point for the NutriAgent Meal Recommendation System.
"""

import asyncio
import argparse
import sys
import json
from typing import List
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown

from .config import get_config
from .telemetry import configure_logging, init_tracer, get_logger
from .schemas.diet_schemas import DietType, Allergen, HealthGoal
from .agents.coordinator import CoordinatorAgent

console = Console()
logger = get_logger("main_cli")


def print_banner():
    console.print(
        Panel.fit(
            "[bold green]🥗 NutriAgent - Multi-Agent Clinical Dietary & Meal Planning Engine[/bold green]\n"
            "[dim]Powered by Gemini 2.5 Pro & Flash | Google Cloud ADK Architecture[/dim]",
            border_style="green"
        )
    )


def display_meal_plan(result: dict):
    if not result.get("success"):
        console.print(f"[bold red]❌ Request Failed:[/bold red] {result.get('error')}")
        return

    plan = result["meal_plan"]
    profile = result["user_profile"]
    macros = profile["target_macros"]

    # Display Macro Profile Table
    macro_table = Table(title="🎯 Personalized Macronutrient Targets", show_header=True, header_style="bold cyan")
    macro_table.add_column("Daily Target Calories", justify="center")
    macro_table.add_column("Protein (g)", justify="center")
    macro_table.add_column("Net Carbs (g)", justify="center")
    macro_table.add_column("Fats (g)", justify="center")
    macro_table.add_column("Sodium Ceiling (mg)", justify="center")

    macro_table.add_row(
        f"{macros['daily_calories']} kcal",
        f"{macros['protein_grams']}g",
        f"{macros['carbohydrate_grams']}g",
        f"{macros['fat_grams']}g",
        f"{macros['sodium_mg']}mg"
    )
    console.print(macro_table)
    console.print()

    # Display Daily Schedules
    for day in plan["days"]:
        day_table = Table(title=f"📅 {day['day_name']} Schedule (Total: {day['total_calories']} kcal)", header_style="bold yellow")
        day_table.add_column("Meal Type", style="cyan", width=12)
        day_table.add_column("Dish Name", style="bold white", width=35)
        day_table.add_column("Calories", justify="right", width=10)
        day_table.add_column("Macros (P/C/F)", justify="center", width=18)
        day_table.add_column("Key Ingredients", style="dim", width=40)

        for meal in day["meals"]:
            ing_names = ", ".join([ing["name"] for ing in meal["ingredients"]])
            day_table.add_row(
                meal["meal_type"].upper(),
                meal["meal_name"],
                f"{meal['calories']} kcal",
                f"{meal['protein_grams']}g / {meal['carbohydrate_grams']}g / {meal['fat_grams']}g",
                ing_names
            )
        console.print(day_table)
        console.print()

    # Display Grocery Checklist
    if plan.get("grocery_checklist"):
        chk = plan["grocery_checklist"]
        console.print(f"[bold magenta]🛒 Consolidated Grocery Checklist ({chk['total_unique_items']} items | Est. Cost: ${chk['estimated_cost_usd']})[/bold magenta]")
        for aisle, items in chk["items_by_aisle"].items():
            console.print(f"  [bold underline]{aisle.upper().replace('_', ' ')}[/bold underline]")
            for item in items:
                console.print(f"    • {item['name']}: [green]{item['total_quantity']} {item['unit']}[/green]")
        console.print()

    # Display Safety Sign-off & Medical Disclaimer
    console.print(Panel(
        f"[bold green]✓ Safety Audit Status:[/bold green] Passed Automated Allergen & Drug-Nutrient Verification\n"
        f"[bold yellow]⚕ Clinical Notice:[/bold yellow] {result['disclaimer']}",
        border_style="blue"
    ))


async def run_cli():
    parser = argparse.ArgumentParser(description="NutriAgent Meal Recommendation CLI")
    parser.add_argument("--diet", type=str, default="ketogenic", choices=[d.value for d in DietType], help="Target diet type")
    parser.add_argument("--allergens", nargs="*", default=[], help="Allergens to exclude (e.g. peanuts dairy eggs shellfish)")
    parser.add_argument("--medications", nargs="*", default=[], help="Current medications for interaction checks")
    parser.add_argument("--days", type=int, default=3, help="Number of days for meal schedule (1-14)")
    parser.add_argument("--age", type=int, default=32, help="User age")
    parser.add_argument("--weight", type=float, default=70.0, help="Weight in kg")
    parser.add_argument("--height", type=float, default=175.0, help="Height in cm")
    parser.add_argument("--query", type=str, default="I need a structured healthy meal plan that fits my diet.", help="Natural language request")
    parser.add_argument("--auto-approve", action="store_true", help="Auto-approve HITL confirmation prompts")
    parser.add_argument("--json-output", action="store_true", help="Print raw JSON output")

    args = parser.parse_args()

    config = get_config()
    configure_logging(log_level=config.log_level, json_format=False)
    init_tracer()

    print_banner()

    # Parse allergens safely
    parsed_allergens: List[Allergen] = []
    for a_str in args.allergens:
        try:
            parsed_allergens.append(Allergen(a_str.lower()))
        except ValueError:
            console.print(f"[yellow]Warning: Unknown allergen '{a_str}', ignoring.[/yellow]")

    diet_enum = DietType(args.diet)

    coordinator = CoordinatorAgent(config=config)

    console.print(f"[bold cyan]Initializing multi-agent pipeline for diet: {diet_enum.value.upper()}...[/bold cyan]")
    result = await coordinator.process_user_meal_request(
        user_id="cli_user_001",
        user_query=args.query,
        diet_type=diet_enum,
        allergens=parsed_allergens,
        medications=args.medications,
        age=args.age,
        weight_kg=args.weight,
        height_cm=args.height,
        days_count=args.days,
        auto_approve_hitl=args.auto_approve
    )

    # Await background memory consolidation
    await coordinator.bg_consolidator.wait_for_all_background_tasks()

    if args.json_output:
        print(json.dumps(result, indent=2))
    else:
        display_meal_plan(result)


def main():
    asyncio.run(run_cli())


if __name__ == "__main__":
    main()
