import os
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes

def setup_telemetry(service_name: str):
    """
    Initializes OpenTelemetry Tracing.
    Exports data to the OTel Collector via gRPC.
    """
    # Check if tracing is enabled
    if os.getenv("ENABLE_TRACING", "false").lower() != "true":
        return

    # Define Resource (Service Identity)
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: service_name,
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: os.getenv("APP_ENV", "production")
    })

    # Setup Provider
    provider = TracerProvider(resource=resource)
    
    # Setup Exporter (points to OTel Collector sidecar/service)
    # Default OTLP gRPC port is 4317
    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")
    exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
    
    # Batch Processor for performance
    processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(processor)

    # Set Global Tracer
    trace.set_tracer_provider(provider)