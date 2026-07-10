// Unique Constraints
CREATE CONSTRAINT unique_document_id IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE;
CREATE CONSTRAINT unique_case_id IF NOT EXISTS FOR (c:Case) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT unique_compliance_id IF NOT EXISTS FOR (r:ComplianceRule) REQUIRE r.id IS UNIQUE;

// Performance Indexes
CREATE INDEX case_equip_type_idx IF NOT EXISTS FOR (c:Case) ON (c.equipment_type);
CREATE INDEX case_location_idx IF NOT EXISTS FOR (c:Case) ON (c.location_context);
CREATE INDEX rule_equip_type_idx IF NOT EXISTS FOR (r:ComplianceRule) ON (r.equipment_type);
CREATE INDEX case_status_idx IF NOT EXISTS FOR (c:Case) ON (c.status);
