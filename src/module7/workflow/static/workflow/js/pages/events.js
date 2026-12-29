import { api, queryString } from "../api.js";
import {
    emptyState,
    el,
    formField,
    formatEventDate,
    pageHead,
    pagination,
    problemAlert,
    renderLoading,
    replace,
} from "../ui.js";

const PAGE_SIZE = 9;

function filtersFromQuery(query) {
    return {
        search: query.search || "",
        place: query.place || "",
        date_from: query.date_from || "",
        date_to: query.date_to || "",
        registration_closed: query.registration_closed || "",
        ordering: query.ordering || "-date",
    };
}

function activeFilterCount(filters) {
    return ["search", "place", "date_from", "date_to", "registration_closed"].filter(
        (key) => filters[key]
    ).length;
}

function eventCard(event) {
    const capacity = event.max_members
        ? `${event.registered_count} / ${event.max_members} участников`
        : `${event.registered_count} участников · без ограничения`;
    const rating =
        event.average_rating > 0
            ? `Рейтинг ${Number(event.average_rating).toFixed(1)} / 5`
            : "Оценок пока нет";
    return el(
        "a",
        {
            class: "card event-card",
            href: `/workflow/events/${event.id}`,
            "data-link": true,
        },
        el(
            "div",
            { class: "cluster", style: { justifyContent: "space-between" } },
            el(
                "span",
                {
                    class: `badge ${
                        event.registration_closed ? "badge--cancelled" : "badge--approved"
                    }`,
                },
                event.registration_closed ? "Регистрация закрыта" : "Регистрация открыта"
            ),
            event.questions?.length
                ? el("span", { class: "badge badge--pending" }, "Есть доп. вопросы")
                : null
        ),
        el("h2", {}, event.title),
        el("div", { class: "event-card__meta" },
            el("span", {}, `Когда: ${formatEventDate(event)}`),
            el("span", {}, `Где: ${event.place}`),
            el("span", {}, capacity),
            el("span", {}, rating)
        ),
        el("p", { class: "muted small clamp-2", style: { margin: "0" } }, event.description),
        el(
            "div",
            { class: "event-card__footer" },
            el("span", { class: "muted small" }, "Открыть карточку →")
        )
    );
}

export async function render(container, ctx) {
    const filters = filtersFromQuery(ctx.query);
    const page = Math.max(1, Number.parseInt(ctx.query.page || "1", 10) || 1);

    const searchInput = el("input", {
        type: "search",
        id: "events-search",
        name: "search",
        value: filters.search,
        placeholder: "Название, описание или место",
        autocomplete: "off",
    });
    const placeInput = el("input", {
        type: "text",
        id: "events-place",
        name: "place",
        value: filters.place,
        placeholder: "Например, ауд. 3-21",
    });
    const dateFromInput = el("input", {
        type: "date",
        id: "events-date-from",
        name: "date_from",
        value: filters.date_from,
    });
    const dateToInput = el("input", {
        type: "date",
        id: "events-date-to",
        name: "date_to",
        value: filters.date_to,
    });
    const closedSelect = el(
        "select",
        { id: "events-registration-closed", name: "registration_closed" },
        el("option", { value: "" }, "Все мероприятия"),
        el("option", { value: "false" }, "Регистрация открыта"),
        el("option", { value: "true" }, "Регистрация закрыта")
    );
    closedSelect.value = filters.registration_closed;
    const orderingSelect = el(
        "select",
        { id: "events-ordering", name: "ordering" },
        el("option", { value: "-date" }, "Сначала новые"),
        el("option", { value: "date" }, "Сначала ранние"),
        el("option", { value: "title" }, "По названию (А–Я)"),
        el("option", { value: "-title" }, "По названию (Я–А)")
    );
    orderingSelect.value = filters.ordering;

    const formError = el("div", { hidden: true });
    const results = el("div");

    const form = el(
        "form",
        { class: "card filters", novalidate: true },
        el("h2", { style: { marginBottom: "0.85rem" } }, "Поиск и фильтры"),
        formError,
        el(
            "div",
            { class: "form-row" },
            formField({ id: "events-search", label: "Поиск", control: searchInput }),
            formField({ id: "events-place", label: "Место проведения", control: placeInput }),
            formField({ id: "events-date-from", label: "Дата с", control: dateFromInput }),
            formField({ id: "events-date-to", label: "Дата по", control: dateToInput }),
            formField({
                id: "events-registration-closed",
                label: "Регистрация",
                control: closedSelect,
            }),
            formField({ id: "events-ordering", label: "Сортировка", control: orderingSelect })
        ),
        el(
            "div",
            { class: "toolbar", style: { marginTop: "1rem" } },
            el(
                "button",
                { type: "submit", class: "btn btn--primary" },
                "Применить фильтры"
            ),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--secondary",
                    onclick: () => ctx.navigate("/workflow/events"),
                },
                "Сбросить"
            )
        )
    );

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        formError.hidden = true;
        const data = new FormData(form);
        const next = {
            search: String(data.get("search") || "").trim(),
            place: String(data.get("place") || "").trim(),
            date_from: String(data.get("date_from") || ""),
            date_to: String(data.get("date_to") || ""),
            registration_closed: String(data.get("registration_closed") || ""),
            ordering: String(data.get("ordering") || "-date"),
        };
        if (next.ordering === "-date") delete next.ordering;
        ctx.navigate(`/workflow/events${queryString(next)}`);
    });

    replace(
        container,
        pageHead({
            title: "Мероприятия",
            description:
                "Афиша молодёжного центра ИКИТ: выбирайте событие, изучайте детали и подавайте заявку на участие.",
        }),
        form,
        results
    );
    renderLoading(results, "Загружаем мероприятия…");

    const params = {
        search: filters.search,
        place: filters.place,
        date_from: filters.date_from,
        date_to: filters.date_to,
        registration_closed: filters.registration_closed,
        ordering: filters.ordering,
        page,
        page_size: PAGE_SIZE,
    };

    try {
        const data = await api.get(`/events/${queryString(params)}`, {
            signal: ctx.signal,
        });
        if (ctx.signal.aborted) return;

        const filtered = activeFilterCount(filters) > 0;
        if (!data.results.length) {
            replace(
                results,
                emptyState(
                    filtered
                        ? "По выбранным фильтрам мероприятий нет"
                        : "Мероприятий пока нет",
                    filtered
                        ? "Измените условия поиска или сбросьте фильтры."
                        : "Как только организаторы добавят события, они появятся здесь.",
                    filtered
                        ? el(
                              "button",
                              {
                                  type: "button",
                                  class: "btn btn--secondary",
                                  onclick: () => ctx.navigate("/workflow/events"),
                              },
                              "Сбросить фильтры"
                          )
                        : null
                )
            );
            return;
        }

        const currentParams = {
            ...filters,
            ordering: filters.ordering === "-date" ? "" : filters.ordering,
        };
        replace(
            results,
            el(
                "div",
                { class: "grid-2", style: { gridTemplateColumns: "1fr" } },
                el(
                    "div",
                    { class: "event-grid" },
                    data.results.map((event) => eventCard(event))
                )
            ),
            pagination({
                count: data.count,
                page,
                pageSize: PAGE_SIZE,
                onPage: (nextPage) =>
                    ctx.navigate(
                        `/workflow/events${queryString({
                            ...currentParams,
                            page: nextPage > 1 ? nextPage : "",
                        })}`
                    ),
            })
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            results,
            problemAlert(error, "Не удалось загрузить мероприятия"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--primary",
                    style: { marginTop: "0.8rem" },
                    onclick: () => ctx.navigate(window.location.pathname + window.location.search, {
                        replace: true,
                    }),
                },
                "Повторить"
            )
        );
    }
}
