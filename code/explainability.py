def rationale(spend,budget,has_evidence):
    left=max(0,round(budget-spend,2))
    return f"${spend:.2f} assigned from ${budget:.2f}; ${left:.2f} remains unallocated. " + ('Settled outcomes and secondary evidence informed eligible placements.' if has_evidence else 'No sufficiently supported placement was identified.')
