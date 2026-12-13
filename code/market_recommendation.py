def rank_by_market(candidates):
    return sorted(candidates,key=lambda c:(float('inf') if c.get('cpo') is None else c['cpo'],c.get('country','')))
