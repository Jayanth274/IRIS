"""
Unit and integration tests for the IRIS Neo4j GraphService.
"""

import unittest
from datetime import datetime, timezone
from contracts.enums import EquipmentType, FailureMode, CaseStatus, ConfidenceBand, ComparisonOperator
from contracts.issue import Issue
from contracts.compliance import ComplianceRule
from contracts.agent import AgentResponse, AgentType
from services.graph_service import GraphService


class TestGraphService(unittest.TestCase):
    """
    Integration tests running against the local Neo4j instance.
    """

    @classmethod
    def setUpClass(cls):
        """
        Set up the graph service connection for the entire class.
        """
        cls.service = GraphService()

    @classmethod
    def tearDownClass(cls):
        """
        Close the graph service connection when done.
        """
        cls.service.close()

    def setUp(self):
        """
        Clear nodes before each test to maintain isolation.
        """
        with self.service.driver.session(database=self.service.database) as session:
            # Delete all nodes and relationships in the test database
            session.run("MATCH (n) DETACH DELETE n")

    def tearDown(self):
        """
        Clear nodes after each test.
        """
        with self.service.driver.session(database=self.service.database) as session:
            session.run("MATCH (n) DETACH DELETE n")

    def test_schema_initialization(self):
        """
        Tests that constraints and indexes can be initialized from the cypher script.
        """
        self.service.initialize_schema()
        
        # Query Neo4j for existing constraints
        with self.service.driver.session(database=self.service.database) as session:
            res = session.run("SHOW CONSTRAINTS").data()
            names = [constraint["name"] for constraint in res]
            
            self.assertIn("unique_case_id", names)
            self.assertIn("unique_compliance_id", names)
            self.assertIn("unique_document_id", names)

    def test_upsert_case(self):
        """
        Tests that upsert_case correctly creates and updates Case nodes.
        """
        issue = Issue(
            id="issue-001",
            title="Pump Cavitation",
            description="High noise levels on pump P-101.",
            equipment_type=EquipmentType.PUMP,
            failure_mode=FailureMode.CAVITATION,
            location_context="Crude Unit 1",
            reported_at=datetime.now(timezone.utc),
            status=CaseStatus.OPEN
        )
        self.service.upsert_case(issue)

        # Retrieve the case from Neo4j
        with self.service.driver.session(database=self.service.database) as session:
            record = session.run("MATCH (c:Case {id: 'issue-001'}) RETURN c").single()
            self.assertIsNotNone(record)
            node = record["c"]
            self.assertEqual(node["title"], "Pump Cavitation")
            self.assertEqual(node["equipment_type"], "PUMP")
            self.assertEqual(node["status"], "OPEN")

        # Update the status and upsert again
        issue.status = CaseStatus.RESOLVED
        self.service.upsert_case(issue)

        with self.service.driver.session(database=self.service.database) as session:
            record = session.run("MATCH (c:Case {id: 'issue-001'}) RETURN c").single()
            node = record["c"]
            self.assertEqual(node["status"], "RESOLVED")

    def test_upsert_compliance_rule(self):
        """
        Tests that upsert_compliance_rule correctly creates and updates ComplianceRule nodes.
        """
        rule = ComplianceRule(
            id="rule-001",
            rule_name="Max Boiler Temperature",
            regulation_source="OSHA 1910.119",
            equipment_type=EquipmentType.BOILER,
            location_context="Boiler House 2",
            rule_type="max_temperature",
            value=450.0,
            unit="C",
            comparison=ComparisonOperator.LESS_THAN_OR_EQUAL
        )
        self.service.upsert_compliance_rule(rule)

        with self.service.driver.session(database=self.service.database) as session:
            record = session.run("MATCH (r:ComplianceRule {id: 'rule-001'}) RETURN r").single()
            self.assertIsNotNone(record)
            node = record["r"]
            self.assertEqual(node["rule_name"], "Max Boiler Temperature")
            self.assertEqual(node["equipment_type"], "BOILER")
            self.assertEqual(node["value"], 450.0)

    def test_get_filtered_candidates(self):
        """
        Tests that get_filtered_candidates returns the correct candidates matching the criteria.
        """
        c1 = Issue(
            id="case-1",
            title="Pump Leak",
            description="Leaking flange.",
            equipment_type=EquipmentType.PUMP,
            failure_mode=FailureMode.LEAK,
            location_context="Zone 3 - Reflux Section",
            reported_at=datetime.now(timezone.utc),
            status=CaseStatus.RESOLVED
        )
        c2 = Issue(
            id="case-2",
            title="Compressor Vibration",
            description="High vibration on main compressor.",
            equipment_type=EquipmentType.COMPRESSOR,
            failure_mode=FailureMode.VIBRATION,
            location_context="Zone 3 - Compressor Hall",
            reported_at=datetime.now(timezone.utc),
            status=CaseStatus.RESOLVED
        )
        c3 = Issue(
            id="case-3",
            title="Control Valve Blockage",
            description="Blocked valve inlet.",
            equipment_type=EquipmentType.VALVE,
            failure_mode=FailureMode.BLOCKAGE,
            location_context="Zone 4 - Tank Farm",
            reported_at=datetime.now(timezone.utc),
            status=CaseStatus.RESOLVED
        )

        self.service.upsert_case(c1)
        self.service.upsert_case(c2)
        self.service.upsert_case(c3)

        # Filter by PUMP and 'Zone 3'
        candidates = self.service.get_filtered_candidates(EquipmentType.PUMP, "Zone 3")
        self.assertEqual(candidates, ["case-1"])

        # Filter by COMPRESSOR and 'Zone 3'
        candidates_comp = self.service.get_filtered_candidates(EquipmentType.COMPRESSOR, "Zone 3")
        self.assertEqual(candidates_comp, ["case-2"])

        # Filter by PUMP and 'Zone 4' (no match)
        candidates_none = self.service.get_filtered_candidates(EquipmentType.PUMP, "Zone 4")
        self.assertEqual(len(candidates_none), 0)

    def test_upsert_violation_gating(self):
        """
        Tests that upsert_violation raises ValueError if human_reviewed is False
        and successfully writes the relationship when human_reviewed is True.
        """
        issue = Issue(
            id="case-violate",
            title="Valve Overheating",
            description="Overheating control valve.",
            equipment_type=EquipmentType.VALVE,
            failure_mode=FailureMode.OVERHEATING,
            location_context="Crude Unit 1",
            reported_at=datetime.now(timezone.utc),
            status=CaseStatus.OPEN
        )
        rule = ComplianceRule(
            id="rule-violate",
            rule_name="Max Valve Temp Limit",
            regulation_source="API 553",
            equipment_type=EquipmentType.VALVE,
            location_context="Crude Unit 1",
            rule_type="max_temperature",
            value=200.0,
            unit="C",
            comparison=ComparisonOperator.LESS_THAN_OR_EQUAL
        )
        self.service.upsert_case(issue)
        self.service.upsert_compliance_rule(rule)

        # 1. Unreviewed response should raise ValueError
        unreviewed_response = AgentResponse(
            id="resp-unreviewed",
            issue_id="case-violate",
            agent_type=AgentType.COMPLIANCE,
            response_text="Potential safety violation found.",
            confidence_score=0.9,
            confidence_band=ConfidenceBand.STRONG_MATCH,
            human_reviewed=False
        )

        with self.assertRaises(ValueError):
            self.service.upsert_violation("case-violate", "rule-violate", unreviewed_response)

        # 2. Reviewed response should write to database
        reviewed_response = AgentResponse(
            id="resp-reviewed",
            issue_id="case-violate",
            agent_type=AgentType.COMPLIANCE,
            response_text="Confirmed safety violation.",
            confidence_score=0.9,
            confidence_band=ConfidenceBand.STRONG_MATCH,
            human_reviewed=True,
            human_decision="Approved violation log",
            reviewed_by="engineer-01",
            reviewed_at=datetime.now(timezone.utc)
        )

        self.service.upsert_violation("case-violate", "rule-violate", reviewed_response)

        # Verify relation exists in database with properties
        with self.service.driver.session(database=self.service.database) as session:
            record = session.run("""
                MATCH (c:Case {id: 'case-violate'})-[v:VIOLATES]->(r:ComplianceRule {id: 'rule-violate'})
                RETURN v
            """).single()
            
            self.assertIsNotNone(record)
            rel = record["v"]
            self.assertEqual(rel["confidence_score"], 0.9)
            self.assertEqual(rel["confidence_band"], "strong_match")
            self.assertEqual(rel["reviewed_by"], "engineer-01")


if __name__ == "__main__":
    unittest.main()
