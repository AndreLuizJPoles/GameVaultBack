from fastapi import APIRouter

from app.api.v1 import (
    achievements,
    auth,
    feed,
    follows,
    games,
    health,
    library,
    lists,
    notifications,
    rankings,
    ratings,
    recommendations,
    reviews,
    stats,
    users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(games.router)
api_router.include_router(library.router)
api_router.include_router(ratings.router)
api_router.include_router(stats.router)
api_router.include_router(recommendations.router)
api_router.include_router(achievements.router)
api_router.include_router(users.router)
api_router.include_router(reviews.router)
api_router.include_router(lists.router)
api_router.include_router(rankings.router)
api_router.include_router(follows.router)
api_router.include_router(feed.router)
api_router.include_router(notifications.router)
