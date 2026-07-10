"""
Graph service layer for IRIS to interact with Neo4j.
"""

import os
from typing import List
from dotenv import load_dotenv
from neo4j import GraphDatabase

from contracts.enums import EquipmentType
from contracts.issue import Issue
from contracts.compliance import ComplianceRule
from contracts.agent import AgentResponse

# Load environment configuration
load_dotenv()


class GraphService:
    """
    Service class managing the Neo4j database connection and operations.
    """

    def __init__(self):
        """
        Initializes the Neo4j driver using environment configurations.
        """
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = os.getenv("NEO4J_USER", "neo4j")
        self.password = os.getenv("NEO4J_PASSWORD", "password")
        self.database = os.getenv("NEO4J_DATABASE", "iris")

        # Establish Neo4j driver connection
        self.driver = GraphDatabase.driver(
            self.uri,
            auth=(self.user, self.password)
        )

    def close(self):
        """
        Closes the Neo4j driver connection.
        """
        if self.driver:
            self.driver.close()

    def initialize_schema(self):
        """
        Reads infrastructure/init.cypher and executes constraints and indexes in Neo4j.
        """
        cypher_file_path = os.path.join("infrastructure", "init.cypher")
        if not os.path.exists(cypher_file_path):
            raise FileNotFoundError(f"Cypher initialization file not found at: {cypher_file_path}")

        with open(cypher_file_path, "r", encoding="utf-8") as f:
            cypher_content = f.read()

        # Split multiple cypher queries separated by semicolons
        queries = [q.strip() for q in cypher_content.split(";") if q.strip()]

        with self.driver.session(database=self.database) as session:
            for query in queries:
                session.run(query)

    def upsert_case(self, issue: Issue):
        """
        Creates or updates a Case node representing an Issue incident in Neo4j.

        Args:
            issue (Issue): The issue contract instance to write.
        """
        query = """
        MERGE (c:Case {id: $id})
        ON CREATE SET c.title = $title,
                      c.description = $description,
                      c.equipment_type = $equipment_type,
                      c.failure_mode = $failure_mode,
                      c.location_context = $location_context,
                      c.reported_at = $reported_at,
                      c.status = $status
        ON MATCH SET c.title = $title,
                     c.description = $description,
                     c.equipment_type = $equipment_type,
                     c.failure_mode = $failure_mode,
                     c.location_context = $location_context,
                     c.reported_at = $reported_at,
                     c.status = $status
        """
        params = {
            "id": issue.id,
            "title": issue.title,
            "description": issue.description,
            "equipment_type": issue.equipment_type.value,
            "failure_mode": issue.failure_mode.value,
            "location_context": issue.location_context,
            "reported_at": issue.reported_at.isoformat(),
            "status": issue.status.value
        }
        with self.driver.session(database=self.database) as session:
            session.run(query, params)

    def upsert_compliance_rule(self, rule: ComplianceRule):
        """
        Creates or updates a ComplianceRule node representing a regulation threshold constraint.

        Args:
            rule (ComplianceRule): The compliance rule contract instance to write.
        """
        query = """
        MERGE (r:ComplianceRule {id: $id})
        ON CREATE SET r.rule_name = $rule_name,
                      r.regulation_source = $regulation_source,
                      r.equipment_type = $equipment_type,
                      r.location_context = $location_context,
                      r.rule_type = $rule_type,
                      r.value = $value,
                      r.unit = $unit,
                      r.comparison = $comparison
        ON MATCH SET r.rule_name = $rule_name,
                     r.regulation_source = $regulation_source,
                     r.equipment_type = $equipment_type,
                     r.location_context = $location_context,
                     r.rule_type = $rule_type,
                     r.value = $value,
                     r.unit = $unit,
                     r.comparison = $comparison
        """
        params = {
            "id": rule.id,
            "rule_name": rule.rule_name,
            "regulation_source": rule.regulation_source,
            "equipment_type": rule.equipment_type.value,
            "location_context": rule.location_context,
            "rule_type": rule.rule_type,
            "value": rule.value,
            "unit": rule.unit,
            "comparison": rule.comparison.value
        }
        with self.driver.session(database=self.database) as session:
            session.run(query, params)

    def upsert_violation(self, case_id: str, rule_id: str, agent_response: AgentResponse):
        """
        Creates or updates a VIOLATES relationship between a Case and a ComplianceRule in Neo4j.
        Gated by the human_reviewed attribute of the AgentResponse.

        Args:
            case_id (str): The ID of the source Case node.
            rule_id (str): The ID of the target ComplianceRule node.
            agent_response (AgentResponse): The AgentResponse showing compliance check results.

        Raises:
            ValueError: If the agent response is not human reviewed.
        """
        if not agent_response.human_reviewed:
            raise ValueError("Violation relation can only be created if human reviewed is True.")

        query = """
        MATCH (c:Case {id: $case_id})
        MATCH (r:ComplianceRule {id: $rule_id})
        MERGE (c)-[v:VIOLATES]->(r)
        SET v.confidence_score = $confidence_score,
            v.confidence_band = $confidence_band,
            v.reviewed_by = $reviewed_by,
            v.reviewed_at = $reviewed_at
        """
        params = {
            "case_id": case_id,
            "rule_id": rule_id,
            "confidence_score": agent_response.confidence_score,
            "confidence_band": agent_response.confidence_band.value,
            "reviewed_by": agent_response.reviewed_by,
            "reviewed_at": agent_response.reviewed_at.isoformat() if agent_response.reviewed_at else None
        }
        with self.driver.session(database=self.database) as session:
            result = session.run(query, params)
            summary = result.consume()
            # Verify that both endpoints existed and the relationship was actually created/updated
            if summary.counters.relationships_created == 0 and summary.counters.properties_set == 0:
                # Let's perform a safety check: verify if the nodes exist
                check_query = """
                MATCH (c:Case {id: $case_id})
                MATCH (r:ComplianceRule {id: $rule_id})
                RETURN count(c) > 0 AS has_case, count(r) > 0 AS has_rule
                """
                check_res = session.run(check_query, {"case_id": case_id, "rule_id": rule_id}).single()
                if not check_res:
                    raise ValueError(f"Endpoint nodes do not exist for Case {case_id} or Rule {rule_id}.")
                if not check_res["has_case"] or not check_res["has_rule"]:
                    raise ValueError(
                        f"Both Case and ComplianceRule nodes must exist. "
                        f"Found Case: {check_res['has_case']}, Rule: {check_res['has_rule']}."
                    )

    def get_filtered_candidates(self, equipment_type: EquipmentType, location_context: str) -> List[str]:
        """
        Retrieves unique candidate Case IDs matching the equipment type and location context criteria.

        Args:
            equipment_type (EquipmentType): The equipment type to filter by.
            location_context (str): The location phrase to check against Case.location_context.

        Returns:
            List[str]: List of matching Case IDs.
        """
        query = """
        MATCH (c:Case)
        WHERE c.equipment_type = $equipment_type
          AND toLower(c.location_context) CONTAINS toLower($location_context)
        RETURN c.id AS id
        """
        params = {
            "equipment_type": equipment_type.value,
            "location_context": location_context
        }
        with self.driver.session(database=self.database) as session:
            result = session.run(query, params)
            return [record["id"] for record in result]
