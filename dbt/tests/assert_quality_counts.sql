with expected (issue, events) as (

    values
        ('negative_interval', 5),
        ('tsn_inverted', 8),
        ('csn_inverted', 5)

),

actual as (

    select issue, events
    from {{ ref('mart_quality_issues') }}

)

select
    coalesce(e.issue, a.issue) as issue,
    e.events as expected_events,
    a.events as actual_events
from expected e
full outer join actual a
    on e.issue = a.issue
where coalesce(e.events, -1) <> coalesce(a.events, -1)
