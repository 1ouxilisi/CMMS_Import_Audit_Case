with source as (

    select * from {{ ref('cmms_repaired') }}

),

renamed as (

    select
        trim(engine_id) as engine_id,
        trim(part_id) as part_id,
        cast(off_date as date) as off_date,
        cast(on_date as date) as on_date,
        cast(tsn_off as double) as tsn_off,
        cast(tsn_on as double) as tsn_on,
        cast(csn_off as double) as csn_off,
        cast(csn_on as double) as csn_on,
        cast(days_on_wing as integer) as audit_days_on_wing,
        lower(trim(audit_level)) as audit_level
    from source

),

calculated as (

    select
        *,
        date_diff('day', on_date, off_date) as calculated_days_on_wing
    from renamed

),

keyed as (

    select
        *,
        engine_id
            || '|' || part_id
            || '|' || cast(off_date as varchar)
            || '|' || cast(on_date as varchar) as event_key
    from calculated

)

select * from keyed
