"""The tap: its settings and its two streams."""

from __future__ import annotations

from singer_sdk import Tap
from singer_sdk import typing as th

from tap_skip_the_rest.streams import SoftwareChanges, SoftwareCosts


class TapSkipTheRest(Tap):
    """What your team's software costs, and what changed."""

    name = "tap-skip-the-rest"

    config_jsonschema = th.PropertiesList(
        th.Property(
            "software",
            th.ArrayType(
                th.ObjectType(
                    th.Property("tool", th.StringType, required=True),
                    th.Property("people", th.IntegerType, required=True),
                )
            ),
            required=True,
            title="Software",
            description=(
                "The tools your team uses and for how many people: a list of objects with "
                "`tool` (its name, or the address of its site) and `people`."
            ),
        ),
        th.Property(
            "pay",
            th.StringType,
            allowed_values=["month", "year"],
            title="Pay",
            description=(
                "`year`: whatever costs least over a year, paid at once. `month`: only what can be "
                "stopped any month. Left out: the price by the month."
            ),
        ),
        th.Property(
            "start_date",
            th.DateType,
            title="Start Date",
            description="From which day on changes are read. Left out: the last 30 days.",
        ),
        th.Property(
            "api_url",
            th.StringType,
            default="https://skiptherest.com/api",
            title="API URL",
            description="The address of the API. Only for tests.",
        ),
    ).to_dict()

    def discover_streams(self) -> list:
        """Return the streams."""
        return [SoftwareCosts(self), SoftwareChanges(self)]


if __name__ == "__main__":
    TapSkipTheRest.cli()
