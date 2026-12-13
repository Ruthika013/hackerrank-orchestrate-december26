"""Retrieve catalog copy and video segment observations for citation."""
def creatives(store,campaign_id): return store.q('ads',"SELECT * FROM ads WHERE campaign_id=? AND ad_source='campaign'",(campaign_id,))
def video_segments(store,delivery_id,cutoff):
    return store.q('video_segment_metrics','SELECT * FROM video_segment_metrics WHERE delivery_id=? AND reported_on<=? ORDER BY segment_start_ms',(delivery_id,cutoff))
