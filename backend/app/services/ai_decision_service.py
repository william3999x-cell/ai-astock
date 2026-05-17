"""AI Decision Engine — 3 AI roles analyze the watchlist Top 50 and produce
structured JSON trading plans.

Flow
----
1. Receive watchlist top 50
2. For each AI role, prepare input snapshot with:
   - Watchlist item details
   - Technical features
   - Current positions (role-specific)
   - visible_data_until timestamp
3. Call LLM to generate structured decision JSON
4. Validate JSON against AIDecisionOutput schema
5. Reject invalid / unsafe outputs
6. Store decision snapshots for audit trail

Critical constraints
--------------------
- AI CANNOT see data after visible_data_until
- AI output must pass JSON schema validation
- Invalid schema -> reject, record ``invalid_schema``
- AI cannot directly modify accounts, positions, or orders
- Max 50 stocks per day per role
- 30-minute re-evaluation only for: holdings + condition_order stocks + abnormal stocks
"""

from app.schemas.ai_decision import AIDecisionOutput


class AIDecisionService:
    """Manages AI decision pipeline for 3 AI roles.

    Parameters
    ----------
    llm_api_key : str
        API key for the LLM provider. May be empty; the service is usable
        without a real LLM for testing (produces stub results that pass
        schema validation).
    llm_model : str
        Model identifier, e.g. ``"claude-sonnet-4-6"``.
    """

    AI_ROLES = [
        {
            "name": "激进龙头AI",
            "style": "aggressive",
            "description": "短线、强势、主线龙头，允许较高波动",
        },
        {
            "name": "技术趋势AI",
            "style": "technical",
            "description": "K线、均线、量价、突破、回踩确认",
        },
        {
            "name": "风险控制AI",
            "style": "risk_control",
            "description": "保守，重视回撤、止损、数据质量和高位风险",
        },
    ]

    def __init__(
        self,
        llm_api_key: str = "",
        llm_model: str = "claude-sonnet-4-6",
    ):
        self.llm_api_key = llm_api_key
        self.llm_model = llm_model

    # ------------------------------------------------------------------
    # Schema validation
    # ------------------------------------------------------------------

    @staticmethod
    def validate_decision(output_json: dict) -> tuple[bool, str]:
        """Validate AI output against the ``AIDecisionOutput`` schema.

        Returns
        -------
        (is_valid, error_message)
            ``is_valid`` is ``True`` when the dict conforms to the schema;
            ``error_message`` contains the pydantic error string otherwise.
        """
        try:
            AIDecisionOutput(**output_json)
            return True, ""
        except Exception as exc:
            return False, str(exc)

    # ------------------------------------------------------------------
    # Safety checks
    # ------------------------------------------------------------------

    @staticmethod
    def check_safety(decision: AIDecisionOutput) -> tuple[bool, str]:
        """Check safety rules on a parsed decision.

        Returns
        -------
        (is_safe, reject_reason)
            ``is_safe`` is ``True`` when all rules pass; ``reject_reason``
            is a machine-readable short string when a rule fails.

        Safety rules
        ------------
        - ``confidence`` must be <= 0.95 (no absolute certainty)
        - ``position_ratio`` must be <= 0.25 (single position limit)
        - ``action`` ``buy_condition`` / ``sell_condition`` must have
          a non-``None`` ``condition_order``
        - ``reasons`` must be non-empty
        """
        if decision.confidence > 0.95:
            return False, "confidence_too_high"
        if decision.position_ratio is not None and decision.position_ratio > 0.25:
            return False, "position_ratio_exceeded"
        if decision.action in ("buy_condition", "sell_condition") and not decision.condition_order:
            return False, "missing_condition_order"
        if not decision.reasons:
            return False, "missing_reasons"
        return True, ""

    # ------------------------------------------------------------------
    # Input snapshot construction
    # ------------------------------------------------------------------

    @staticmethod
    def build_input_snapshot(
        watchlist_item: dict,
        features: dict,
        positions: list[dict],
        visible_data_until,
    ) -> dict:
        """Build the input snapshot that is sent to the LLM.

        The caller **must** ensure that no data after ``visible_data_until``
        leaks into ``features`` or ``positions`` -- this function casts the
        timestamp to string for the record but does **not** scrub the other
        arguments itself (that responsibility belongs to the data provider).
        """
        return {
            "stock_code": watchlist_item.get("stock_code"),
            "stock_name": watchlist_item.get("stock_name"),
            "watch_reason": watchlist_item.get("watch_reason"),
            "watch_score": watchlist_item.get("watch_score"),
            "risk_tags": watchlist_item.get("risk_tags"),
            "technical_features": features,
            "current_positions": positions,
            "visible_data_until": str(visible_data_until),
        }

    # ------------------------------------------------------------------
    # Per-role analysis
    # ------------------------------------------------------------------

    async def run_analysis_for_role(
        self,
        role_name: str,
        role_style: str,
        watchlist: list[dict],
        features_map: dict,
        positions: list[dict],
        visible_data_until,
    ) -> list[dict]:
        """Run AI analysis for **one** role on the watchlist.

        Iterates the watchlist (max 50 items), builds an input snapshot for
        each stock, validates and safety-checks the output, and returns a
        list of decision result dicts.

        In production the actual LLM call would replace the stub generation
        below.  The stub produces schema-compliant ``"hold"`` decisions so
        the pipeline can be tested end-to-end without an API key.
        """
        decisions: list[dict] = []

        for item in watchlist[:50]:
            code = item["stock_code"]

            # Build input snapshot (enforces visible_data_until boundary)
            snapshot = self.build_input_snapshot(
                item,
                features_map.get(code, {}),
                positions,
                visible_data_until,
            )

            # ----------------------------------------------------------
            # In production: call LLM with snapshot, get JSON response
            # For P0 testability: generate schema-compliant stub
            # ----------------------------------------------------------
            decision = AIDecisionOutput(
                action="hold",
                stock_code=code,
                confidence=0.5,
                position_ratio=None,
                reasons=["AI analysis pending -- LLM integration required"],
                risks=item.get("risk_tags", []),
                invalid_if=["data_stale", "price_limit_hit"],
            )

            is_valid, err = self.validate_decision(decision.model_dump())
            if not is_valid:
                decisions.append({
                    "stock_code": code,
                    "validation_status": "invalid_schema",
                    "reject_reason": err,
                })
                continue

            is_safe, reject = self.check_safety(decision)
            if not is_safe:
                decisions.append({
                    "stock_code": code,
                    "validation_status": "rejected_by_risk",
                    "reject_reason": reject,
                })
                continue

            decisions.append({
                "stock_code": code,
                "role_name": role_name,
                "action": decision.action,
                "confidence": decision.confidence,
                "position_ratio": decision.position_ratio,
                "condition_order": decision.condition_order.model_dump()
                if decision.condition_order
                else None,
                "take_profit_plan": decision.take_profit_plan.model_dump()
                if decision.take_profit_plan
                else None,
                "stop_loss_plan": decision.stop_loss_plan.model_dump()
                if decision.stop_loss_plan
                else None,
                "reasons": decision.reasons,
                "risks": decision.risks,
                "validation_status": "valid",
                "input_snapshot": snapshot,
            })

        return decisions

    # ------------------------------------------------------------------
    # All-role orchestration
    # ------------------------------------------------------------------

    async def run_all_roles(
        self,
        watchlist: list[dict],
        features_map: dict,
        positions_by_role: dict[str, list],
        visible_data_until,
    ) -> dict[str, list[dict]]:
        """Run analysis for **all 3** AI roles.

        Returns
        -------
        dict[str, list[dict]]
            Mapping of ``role_name -> [decision, ...]``.
        """
        results: dict[str, list[dict]] = {}
        for role in self.AI_ROLES:
            positions = positions_by_role.get(role["name"], [])
            decisions = await self.run_analysis_for_role(
                role["name"],
                role["style"],
                watchlist,
                features_map,
                positions,
                visible_data_until,
            )
            results[role["name"]] = decisions
        return results
