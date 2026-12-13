def risks(outcomes,secondary,spend,budget):
    out=[]
    if spend>budget:out.append('budget_exceeded')
    if outcomes is None:out.append('outcome_evidence_missing')
    if secondary is None:out.append('secondary_evidence_missing')
    return out
