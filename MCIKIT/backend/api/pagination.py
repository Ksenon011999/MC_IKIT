from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_page_size(self, request):
        """Проверяет ``page_size`` строго по контракту OpenAPI.

        DRF по умолчанию молча ограничивает значение ``max_page_size``,
        поэтому запрос ``page_size=101`` возвращал 200 вместо 422.
        """

        raw_page_size = request.query_params.get(self.page_size_query_param)
        if raw_page_size is None:
            return self.page_size

        try:
            page_size = int(raw_page_size)
        except (TypeError, ValueError) as exc:
            raise ValidationError({self.page_size_query_param: "Expected an integer."}) from exc

        if page_size < 1 or page_size > self.max_page_size:
            raise ValidationError(
                {
                    self.page_size_query_param: (
                        f"Expected an integer between 1 and {self.max_page_size}."
                    )
                }
            )

        return page_size
