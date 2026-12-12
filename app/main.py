from fastapi import FastAPI
from app.routers.power import router as power_router

from app.routers.about import router as about_router
from app.routers.debug import router as debug_router
from app.routers.events import router as events_router
from app.routers.network import router as network_router
from app.routers.network_admin import router as network_admin_router
from app.routers.status import router as status_router
from app.routers.portal import router as portal_router

app = FastAPI(
    title="Data Ark API",
    version="1.0.0",
    description="REST API for the Data Ark appliance",
    root_path="/api",
    docs_url=None,
    redoc_url=None,
)
app.include_router(power_router)
from app.routers.remote_access import router as remote_access_router
app.include_router(remote_access_router)
from app.routers.home_assistant import router as home_assistant_router
app.include_router(home_assistant_router)

from app.routers.documentation import router as documentation_router
app.include_router(documentation_router)
from app.routers.https_setup import router as https_setup_router
app.include_router(https_setup_router)

from app.routers.bugout import router as bugout_router
app.include_router(bugout_router)

app.include_router(about_router)
app.include_router(status_router)
app.include_router(portal_router)
app.include_router(network_router)
app.include_router(network_admin_router)
app.include_router(events_router)
app.include_router(debug_router)


@app.get("/")
def root():
    return {
        "application": "Data Ark",
        "version": app.version,
        "status": "running",
    }

from app.routers.library import router as library_router
app.include_router(library_router)

from app.routers.callsigns import router as callsigns_router
app.include_router(callsigns_router)

from app.routers.community import router as community_router
app.include_router(community_router)

from app.routers.source_check import router as source_check_router
app.include_router(source_check_router)

from app.routers.integration_health import router as integration_health_router
app.include_router(integration_health_router)

from app.routers.recovery import router as recovery_router
app.include_router(recovery_router)
from app.routers.clone import router as clone_router
app.include_router(clone_router)
from app.routers.external_library import router as external_library_router
app.include_router(external_library_router)
from app.routers.appliance_jobs import router as appliance_jobs_router
app.include_router(appliance_jobs_router)

from app.routers.configuration import router as configuration_router
app.include_router(configuration_router)

from app.routers.software_updates import router as software_updates_router
app.include_router(software_updates_router)

from app.routers.recipient import router as recipient_router
app.include_router(recipient_router)

from app.routers.service_logs import router as service_logs_router
app.include_router(service_logs_router)

from app.routers.personal_reference import router as personal_reference_router
app.include_router(personal_reference_router)

from app.services.reporting import monitor_request
app.middleware("http")(monitor_request)
