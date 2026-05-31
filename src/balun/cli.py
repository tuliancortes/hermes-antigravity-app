"""
CLI entry point: balun run --inputs balun_tables.xlsx --params params.json
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger("balun.cli")


def cmd_run(args: argparse.Namespace) -> None:
    from balun.engine.models import OptimizerInputs, OptimizerParams, EngineConfig
    from balun.engine.optimizer import run_optimizer

    inputs_path = Path(args.inputs)
    if not inputs_path.exists():
        logger.error("Inputs file not found: %s", inputs_path)
        sys.exit(1)

    logger.info("Loading inputs from %s", inputs_path)

    # Load all sheets from the Excel/CSV inputs file
    if inputs_path.suffix.lower() in (".xlsx", ".xls"):
        xl = pd.ExcelFile(inputs_path)
        sheets = {s.lower(): xl.parse(s) for s in xl.sheet_names}
    else:
        logger.error("Only .xlsx supported for --inputs in the CLI.")
        sys.exit(1)

    def get_sheet(name: str, required: bool = True) -> pd.DataFrame | None:
        """Return the sheet DataFrame or None. Empty sheets are treated as absent."""
        df = sheets.get(name)
        if df is None or len(df) == 0:
            if required:
                logger.error("Sheet '%s' not found in %s. Available: %s", name, inputs_path, list(sheets))
                sys.exit(1)
            return None
        return df

    def get_sheet_or_empty(name: str) -> pd.DataFrame:
        """Return sheet DataFrame or empty DataFrame (for constraint tables)."""
        df = get_sheet(name, required=False)
        return df if df is not None else pd.DataFrame()

    def find_forecast_sheet() -> pd.DataFrame | None:
        """Find a sheet whose name starts with 'forecast' (handles 'Forecast 202603' etc.)."""
        for key, df in sheets.items():
            if key.startswith("forecast") and len(df) > 0:
                logger.info("Auto-detected forecast sheet: '%s'", key)
                return df
        return None

    demand_df = get_sheet("demand", required=False)
    forecast_df = get_sheet("forecast", required=False) or find_forecast_sheet()

    # Load params early so ship_month is available for forecast conversion
    if args.params:
        with open(args.params) as f:
            p = json.load(f)
    else:
        p = {}

    ship_month = p.get("ship_month", "2026-03-01")

    # Auto-convert alternative format if detected
    if forecast_df is not None and "seg_a_volume" in [c.strip().lower() for c in forecast_df.columns]:
        from balun.engine.forecast_converter import CustomFormatParams, convert_custom_format
        split_params = CustomFormatParams(ship_month=ship_month)
        forecast_df = convert_custom_format(forecast_df, split_params)
        logger.info("Converted alternative forecast to engine standard format (%d rows)", len(forecast_df))

    inputs = OptimizerInputs(
        carrier_rate=get_sheet("carrier_rate"),
        carrier_zip_zone=get_sheet("carrier_zip_zone"),
        carrier_hubs=get_sheet("carrier_hubs"),
        demand=demand_df,
        forecast=forecast_df,
        products_weights=get_sheet("products_weights", required=False),
        historical_avg_weight=get_sheet("historical_avg_weight", required=False),
        carrier_volume_constraints=get_sheet_or_empty("carrier_volume_constraints"),
        carrier_batch_constraints=get_sheet_or_empty("carrier_batch_constraints"),
        hub_penalty_config=get_sheet_or_empty("hub_penalty_config"),
    )

    # Auto-detect demand_source if not specified: prefer forecast when demand is absent
    default_source = "forecast" if demand_df is None and forecast_df is not None else "actual"
    params = OptimizerParams(
        demand_source=p.get("demand_source", default_source),
        ship_month=ship_month,
        warehouse_by_order_type=p.get("warehouse_by_order_type", {}),
        default_weight_oz=float(p.get("default_weight_oz", 10.0)),
    )

    engine_config = EngineConfig.from_env()
    if args.fast:
        engine_config.max_iterations = 1_000
        engine_config.n_calibration = 50
        logger.info("Fast mode: 1000 optimizer iterations")

    logger.info("Starting Balun optimization run...")

    def progress(iteration, current_cost, best_cost):
        logger.info("  Iter %5d | current $%s | best $%s",
                    iteration, f"{current_cost:,.0f}", f"{best_cost:,.0f}")

    result = run_optimizer(inputs, params, engine_config=engine_config, progress_cb=progress)

    # Print summary
    print("\n" + "=" * 70)
    print("BALUN OPTIMIZATION RESULT")
    print("=" * 70)
    print(f"  Total cost:          ${result.total_cost:>16,.2f}")
    print(f"  Base shipping cost:  ${result.base_cost:>16,.2f}")
    print(f"  Hub penalty:         ${result.hub_penalty_total:>16,.2f}")
    print(f"  Savings vs greedy:   ${result.savings_vs_greedy:>16,.2f}")
    print(f"  Cost per package:    ${result.cost_per_package:>16.4f}")
    print(f"  Total packages:       {result.total_packages:>16,}")
    print(f"  Improvement:          {result.run_metadata['improvement_pct']:>15.2f}%")
    print()

    print("CARRIER ALLOCATION:")
    print(f"  {'Carrier':<12} {'Packages':>12} {'Share':>8} {'Min':>12} {'Feasible':>10}")
    print("  " + "-" * 58)
    for _, row in result.carrier_volume_report.iterrows():
        status = "✓" if row["feasible"] else "⚠ SHORTAGE"
        min_str = f"{row['volume_min']:,.0f}" if row["volume_min"] > 0 else "—"
        print(f"  {row['carrier'].upper():<12} {row['packages']:>12,} {row['share_pct']:>7.1f}% {min_str:>12} {status:>10}")

    print()
    print("OPTIMIZED ALLOCATION: CARRIER × WAREHOUSE")
    print(f"  {'Carrier':<12} {'Warehouse':<12} {'Packages':>12} {'Cost':>14} {'CPO':>10}")
    print("  " + "-" * 64)
    summary = (
        result.lot_assignments
        .groupby(["carrier", "warehouse"])
        .agg(packages=("packages", "sum"), cost=("lot_cost", "sum"))
        .reset_index()
    )
    summary["cpo"] = summary["cost"] / summary["packages"]
    for _, row in summary.sort_values(["carrier", "warehouse"]).iterrows():
        print(f"  {row['carrier'].upper():<12} {row['warehouse'].upper():<12} {row['packages']:>12,} ${row['cost']:>13,.2f} ${row['cpo']:>9.4f}")

    print("=" * 70)

    # Save lot assignments if requested
    if args.output:
        out_path = Path(args.output)
        result.lot_assignments.to_csv(out_path, index=False)
        logger.info("Lot assignments saved to %s", out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Balun — Carrier Allocation Optimizer")
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run the optimizer")
    run_parser.add_argument("--inputs", required=True, help="Path to inputs .xlsx file")
    run_parser.add_argument("--params", help="Path to params .json file (optional)")
    run_parser.add_argument("--output", help="Save lot assignments to this CSV path")
    run_parser.add_argument("--fast", action="store_true", help="Fast mode: 1000 SA iterations (for testing)")

    args = parser.parse_args()

    if args.command == "run":
        cmd_run(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
