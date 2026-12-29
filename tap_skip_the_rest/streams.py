"""The streams: one row per tool and team size and day, and one per change."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from singer_sdk import typing as th
from singer_sdk.exceptions import FatalAPIError
from singer_sdk.streams import RESTStream

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    import requests


class SkipTheRestStream(RESTStream):
    """What the two have in common. The API needs no key and takes 120 questions a minute."""

    @property
    def url_base(self) -> str:
        """The address of the API."""
        return self.config["api_url"].rstrip("/")

    @property
    def http_headers(self) -> dict:
        """Say who asks."""
        return {"User-Agent": f"tap-skip-the-rest/{self._tap.plugin_version}"}


class SoftwareCosts(SkipTheRestStream):
    """What each tool costs for so many people today."""

    name = "software_costs"
    path = "/cost"
    primary_keys = ("tool", "people", "read_on")
    replication_key = None
    schema = th.PropertiesList(
        th.Property("tool", th.StringType, required=True, description="Its name in the API"),
        th.Property("name", th.StringType, description="Its name as people know it"),
        th.Property("people", th.IntegerType, required=True, description="For how many people"),
        th.Property("read_on", th.DateType, required=True, description="The day of this sync, in UTC"),
        th.Property("says", th.StringType, description="The price in words: also free, on request or not known"),
        th.Property("a_month", th.NumberType, description="What it comes to in a month, when known"),
        th.Property("a_year", th.NumberType, description="What it comes to in a year, when known"),
        th.Property("once", th.NumberType, description="Of what is paid once"),
        th.Property("currency", th.StringType, description="The money that the maker asks, never converted"),
        th.Property("plan", th.StringType, description="Which plan that takes"),
        th.Property("paid", th.StringType, description="By the month, a year at once, or once"),
        th.Property("how", th.StringType, description="How the sum is made, or why it isn't known"),
        th.Property("year_at_once", th.StringType, description="What a year at once would be, where that costs less"),
        th.Property("saves_a_year", th.NumberType, description="What paying for a year at once saves"),
        th.Property("source_url", th.StringType, description="The maker's page that the price rests on"),
        th.Property("source_words", th.StringType, description="The words on that page"),
        th.Property("source_seen", th.DateType, description="The day on which they were last seen there"),
        th.Property("page", th.StringType, description="The page for a person"),
    ).to_dict()

    @property
    def partitions(self) -> list[dict]:
        """One question per tool and team size, each once."""
        seen, out = set(), []
        for s in self.config["software"]:
            key = (s["tool"].strip(), int(s["people"]))
            if key not in seen:
                seen.add(key)
                out.append({"asked": key[0], "people": key[1]})
        return out

    def get_url_params(self, context: Mapping[str, Any] | None, next_page_token: Any) -> dict:  # noqa: ARG002
        """Ask for this tool and this many people."""
        params = {"tool": context["asked"], "people": context["people"]}
        if self.config.get("pay"):
            params["pay"] = self.config["pay"]
        return params

    def validate_response(self, response: requests.Response) -> None:
        """A tool that isn't there stops the sync with the API's own words."""
        if response.status_code == 404:
            try:
                why = response.json()["error"]
            except (ValueError, KeyError):
                why = "404 from " + urlparse(response.url).path
            raise FatalAPIError(why)
        super().validate_response(response)

    def parse_response(self, response: requests.Response) -> Iterable[dict]:
        """Make one flat row of the answer."""
        d = response.json()
        c = d.get("costs") or {}
        year = c.get("a_year_at_once") or {}
        seen = (c.get("seen_at") or [{}])[0]
        yield {
            "tool": d["tool"],
            "name": d.get("name"),
            "read_on": dt.datetime.now(dt.timezone.utc).date().isoformat(),
            **{k: c.get(k) for k in ("says", "a_month", "a_year", "once", "currency", "plan", "paid", "how")},
            "year_at_once": year.get("says"),
            "saves_a_year": year.get("saves_a_year"),
            "source_url": seen.get("page"),
            "source_words": seen.get("words"),
            "source_seen": seen.get("seen"),
            "page": d.get("page"),
        }

    def post_process(self, row: dict, context: Mapping[str, Any] | None = None) -> dict | None:
        """Put the number of people in the row."""
        row["people"] = context["people"]
        return row


class SoftwareChanges(SkipTheRestStream):
    """Prices that went up or down, plans that came or went, tools that stopped."""

    name = "software_changes"
    path = "/changed"
    records_jsonpath = "$.changes[*]"
    primary_keys = ("tool", "day", "what", "says")
    replication_key = "day"
    is_sorted = False
    schema = th.PropertiesList(
        th.Property("tool", th.StringType, required=True, description="Its name in the API"),
        th.Property("name", th.StringType, description="Its name as people know it"),
        th.Property("day", th.DateType, required=True, description="The day on which it was seen"),
        th.Property("what", th.StringType, required=True, description="price, plan, limit, point, closed or name"),
        th.Property("says", th.StringType, required=True, description="The change in words"),
        th.Property("was", th.StringType),
        th.Property("now", th.StringType),
        th.Property("dearer", th.BooleanType, description="Of a price: whether it went up"),
        th.Property("page", th.StringType, description="The maker's page that shows it"),
    ).to_dict()

    @property
    def partitions(self) -> list[dict]:
        """One question per tool."""
        return [{"asked": t} for t in dict.fromkeys(s["tool"].strip() for s in self.config["software"])]

    def get_url_params(self, context: Mapping[str, Any] | None, next_page_token: Any) -> dict:  # noqa: ARG002
        """Ask from the last day read, or from start_date."""
        params = {"tool": context["asked"]}
        since = self.get_starting_replication_key_value(context)
        if since:
            params["since"] = str(since)[:10]
        return params

    def post_process(self, row: dict, context: Mapping[str, Any] | None = None) -> dict | None:
        """The name asked stands in where an answer has none."""
        row.setdefault("tool", context["asked"])
        return row
