"""No forecasts are emitted without enough comparable historical observations."""
def forecast(observations):
    # Intentionally conservative: callers get unavailable rather than a made-up estimate.
    if len(observations)<5:return {'value':None,'status':'unavailable','reason':'fewer than five comparable settled observations'}
    vals=[float(x) for x in observations]
    mean=sum(vals)/len(vals)
    return {'value':mean,'status':'projected','method':'historical arithmetic mean','observations':len(vals)}
