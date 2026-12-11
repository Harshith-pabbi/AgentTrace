from app.tracing.storage import TraceStore
from app.evaluation.trace_analytics import TraceAnalytics


store = TraceStore("data/traces/integration_test.jsonl")
events = store.read_events()

analytics = TraceAnalytics()
summary = analytics.summarize(events)

print("Trace Analytics")
print("--------------------")

for metric, value in summary.items():
    print(f"{metric}: {value}")
