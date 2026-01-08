"""
Service factory for dependency injection.

"""

from functools import lru_cache
from app.config import Settings, get_settings
from app.services.data_service import DataService
from app.services.mock_data_service import MockDataService
from app.services.graphql_data_service import GraphQLDataService


@lru_cache()
def get_data_service() -> DataService:
    """
    Factory function that returns the appropriate DataService implementation.

    This is used with FastAPI's dependency injection system.

    """
    settings = get_settings()

    if settings.USE_MOCK_API:
        print("Using MockDataService (development mode)")
        return MockDataService(settings)
    else:
        print("Using GraphQLDataService (production mode)")

        if not settings.GRAPHQL_API_URL or not settings.GRAPHQL_AUTH_TOKEN:
            raise ValueError(
                "GraphQL API configuration missing! "
                "Set GRAPHQL_API_URL and GRAPHQL_AUTH_TOKEN in .env, "
                "or set USE_MOCK_API=true to use mock data."
            )

        return GraphQLDataService(
            api_url=settings.GRAPHQL_API_URL,
            auth_token=settings.GRAPHQL_AUTH_TOKEN
        )


def get_data_service_dependency():
    """
    FastAPI dependency that provides the data service.

    Use this in route dependencies:
        data_service: DataService = Depends(get_data_service_dependency)
    """
    return get_data_service()
