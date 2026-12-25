from fastapi import APIRouter, Depends, HTTPException, Request, Response

from ..resource.jobs import ResourceJobConflict, ResourceJobFailure, ResourceJobRequest, ResourceJobs


def create_resource_jobs_router(jobs) -> APIRouter:
    router = APIRouter(prefix="/api/resource-jobs", include_in_schema=False)

    def resolve(request: Request):
        return jobs if isinstance(jobs, ResourceJobs) else jobs(request)

    @router.get("")
    async def list_resource_jobs(response: Response, jobs: ResourceJobs = Depends(resolve)):
        response.headers["Cache-Control"] = "no-store"
        return await jobs.list()

    @router.get("/{job_id}")
    async def read_resource_job(job_id: str, response: Response, jobs: ResourceJobs = Depends(resolve)):
        job = await jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "资源任务不存在。")
        response.headers["Cache-Control"] = "no-store"
        return job

    @router.post("/{job_id}/cancel")
    async def cancel_resource_job(job_id: str, response: Response, jobs: ResourceJobs = Depends(resolve)):
        try:
            job = await jobs.cancel(job_id)
        except ResourceJobConflict as error:
            raise HTTPException(409, str(error)) from error
        if job is None:
            raise HTTPException(404, "资源任务不存在。")
        response.headers["Cache-Control"] = "no-store"
        return job

    @router.post("", status_code=202)
    async def submit_resource_job(request: ResourceJobRequest, response: Response, jobs: ResourceJobs = Depends(resolve)):
        try:
            job = await jobs.submit(request)
        except ResourceJobConflict as error:
            raise HTTPException(409, str(error)) from error
        except ResourceJobFailure as error:
            raise HTTPException(error.status_code, str(error)) from error
        response.headers["Cache-Control"] = "no-store"
        response.headers["Location"] = f"/admin/api/resource-jobs/{job['jobId']}"
        return job

    return router
