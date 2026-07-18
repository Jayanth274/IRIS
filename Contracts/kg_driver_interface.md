# KG Driver Interface

## filter_cases(equipment_type: str, failure_mode: str) -> list[CaseRecord]
Structured pre-filter (Step 3). Not a full-text search.

## write_case(case: CaseRecord) -> bool
Writes resolved case back to graph (Step 8).

## CaseRecord
{
  case_id: str,
  equipment_type: str,
  failure_mode: str,
  description: str,
  resolution: str | null,
  embedding_vector: float[384] | null,
  timestamp: str | null
}
