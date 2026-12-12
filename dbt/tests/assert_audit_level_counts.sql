with expected (audit_level, events) as (

    values
        ('pass', 77),
        ('warn', 35),
        ('fail', 29)

),

actual as (

    select audit_level, events
    from {{ ref('mart_audit_summary') }}

)

select
    coalesce(e.audit_level, a.audit_level) as audit_level,
    e.events as expected_events,
    a.events as actual_events
from expected e
full outer join actual a
    on e.audit_level = a.audit_level
where coalesce(e.events, -1) <> coalesce(a.events, -1)
