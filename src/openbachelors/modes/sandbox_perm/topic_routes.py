"""sandboxPerm 生息演算: topics of one template share their routes; the request names its topic."""
from functools import cached_property

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute


class TopicRoute(APIRoute):
    """Hand a request to the route of the same path in the router of its topic."""

    @cached_property
    def _handlers(self):
        from . import TOPICS

        # None for a topic without such a route; the version that owns this one is left out.
        found = {
            topic.id: next((route for route in topic.router.routes if route.path == self.path), None) for topic in TOPICS
        }
        return {
            key: route and route.get_route_handler() for key, route in found.items()
            if route is None or route.endpoint is not self.endpoint
        }

    def get_route_handler(self):
        common = super().get_route_handler()

        async def handle(request: Request):
            topic_id = (await request.json()).get("topicId")
            if topic_id not in self._handlers:
                return await common(request)
            handler = self._handlers[topic_id]
            if handler is None:
                return JSONResponse({"result": 1, "error": "This Reclamation topic has no such action"})
            return await handler(request)

        return handle
