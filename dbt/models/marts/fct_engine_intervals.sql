with quality as (

    select * from {{ ref('int_event_quality') }}

),

final as (

    select
        *,
        case
            when not is_missing_critical
                and not is_negative_interval
                and not is_tsn_inverted
                and not is_csn_inverted
                and not is_duplicate_key
            then true
            else false
        end as is_interval_math_ready
    from quality

)

select * from final
