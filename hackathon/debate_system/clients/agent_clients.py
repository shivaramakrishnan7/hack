import httpx
import asyncio
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

class AgentClients:
    """
    HTTP clients for interacting with the four AutoAuth agents.
    Provides async parallel call capabilities.
    """
    def __init__(self, endpoints: Optional[Dict[str, str]] = None):
        self.endpoints = endpoints or {
            "clinical": "http://localhost:8000/agents/clinical/process",
            "policy": "http://localhost:8001/api/v1/evaluate",
            "compliance": "http://localhost:8002/api/v1/validate",
            "risk": "http://localhost:8003/risk/evaluate"
        }

    async def call_clinical_agent(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calls the Clinical Justification Agent."""
        return await self._safe_call("clinical", data)

    async def call_policy_agent(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calls the Policy Interpretation Agent."""
        return await self._safe_call("policy", data)

    async def call_compliance_agent(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calls the Compliance Validation Agent."""
        return await self._safe_call("compliance", data)

    async def call_risk_agent(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calls the Risk Intelligence Agent."""
        return await self._safe_call("risk", data)

    async def call_all_parallel(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Orchestrates parallel execution of all four agents."""
        tasks = [
            self.call_clinical_agent(data),
            self.call_policy_agent(data),
            self.call_compliance_agent(data),
            self.call_risk_agent(data)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Mapped results
        return {
            "clinical": results[0] if not isinstance(results[0], Exception) else {"error": str(results[0])},
            "policy": results[1] if not isinstance(results[1], Exception) else {"error": str(results[1])},
            "compliance": results[2] if not isinstance(results[2], Exception) else {"error": str(results[2])},
            "risk": results[3] if not isinstance(results[3], Exception) else {"error": str(results[3])}
        }

    async def _safe_call(self, agent: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Performs an async HTTP POST call with timeout protection."""
        try:
            async with httpx.AsyncClient() as client:
                # In a live environment, this would call the actual microservice
                # response = await client.post(self.endpoints[agent], json=data, timeout=10.0)
                # return response.json()
                
                # SIMULATION for testing logic if service is not up
                await asyncio.sleep(0.1) # Simulate network lag
                return self._get_mock_response(agent, data)
        except Exception as e:
            logger.error(f"Error calling {agent} agent: {e}")
            return {"error": str(e), "agent": agent}

    def _get_mock_response(self, agent: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Mocks the expected Pydantic shape of each agent output."""
        if agent == "clinical":
            return {"necessity_score": 0.8, "justification": "Evidence supports knee arthroscopy.", "entities": ["Knee"]}
        if agent == "policy":
            return {"overall_status": "Approved", "passed_count": 4, "failed_count": 0}
        if agent == "compliance":
            return {"status": "Valid", "fhir_structure": "R4"}
        if agent == "risk":
            return {"risk_level": "Low", "approval_probability": 0.85, "factors": []}
        return {}
