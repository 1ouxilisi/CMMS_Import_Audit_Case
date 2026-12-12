with expected (engine_id, part_id, days_on_wing, audit_level) as (

    values
        ('B-6036', 'HPT-05', -13, 'fail')

),

actual as (

    select
        engine_id,
        part_id,
        audit_days_on_wing as days_on_wing,
        audit_level
    from {{ ref('fct_engine_intervals') }}
    where engine_id = 'B-6036'
        and part_id = 'HPT-05'

)

select
    e.engine_id,
    e.part_id,
    e.days_on_wing as expected_days,
    a.days_on_wing as actual_days,
    e.audit_level as expected_level,
    a.audit_level as actual_level
from expected e
left join actual a
    on e.engine_id = a.engine_id
    and e.part_id = a.part_id
where a.engine_id is null
    or coalesce(a.days_on_wing, 999) <> e.days_on_wing
    or coalesce(a.audit_level, 'missing') <> e.audit_level
