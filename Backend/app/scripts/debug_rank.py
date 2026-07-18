import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from Services.embeddings.similarity import rank_candidates, score

def make_unit_vector(n, fill=0.01):
    return [fill for _ in range(n)]

q = make_unit_vector(384, 0.02)
c1 = {"case_id":"1","vector":make_unit_vector(384,0.02)}
c2 = {"case_id":"2","vector":make_unit_vector(384,0.01)}
ranked = rank_candidates(q, [c2, c1])
for r in ranked:
    s = r['similarity_score']
    print(r['case_id'], s)
print('scores direct:', score(q, c1['vector']), score(q, c2['vector']))
def dist(a,b):
    return sum((x-y)*(x-y) for x,y in zip(a,b))

print('distances:', dist(q,c1['vector']), dist(q,c2['vector']))
