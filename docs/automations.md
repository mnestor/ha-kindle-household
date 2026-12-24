# Automations and dashboards

These need the integration, which adds the sensors. The examples are for a reader called Ann: replace `ann` with your own reader, and `notify.mobile_app_your_phone` with your own phone. If an entity has another name with you, look under Settings → Devices & services → Kindle household.

To use an automation: Settings → Automations & scenes → Create automation → Create new automation → ⋮ → Edit in YAML, and paste it.

## Tell me when Amazon has to be connected again

The one to have. Without a sign-in nothing is updated.

```yaml
alias: Kindle needs a new sign-in
triggers:
  - trigger: state
    entity_id: binary_sensor.kindle_household_amazon_sign_in
    to: "on"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: Kindle
      message: Amazon has to be connected again. Open Kindle, then Settings.
```

## Tell me when the Kindle collections are stuck

The message says what is in the way, such as a collection at Amazon that already has the name.

```yaml
alias: Kindle collections need a look
triggers:
  - trigger: state
    entity_id: binary_sensor.kindle_household_kindle_collections
    to: "on"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: Kindle
      message: "{{ state_attr('binary_sensor.kindle_household_kindle_collections', 'problems') | join(' ') }}"
```

## Tell me on the day a next book comes out

For a phone instead of, or next to, the app's own email. Series you paused, dropped or hid are left out here too.

```yaml
alias: Next Kindle book is out today
triggers:
  - trigger: time
    at: "08:00:00"
conditions:
  - condition: template
    value_template: "{{ states('sensor.kindle_ann_next_release') == now().date() | string }}"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: Out today
      message: "{{ state_attr('sensor.kindle_ann_next_release', 'title') }}"
```

The sensor holds one book: the first to come out. When two come out on one day, the email names both.

## Warn me when the Kindle Unlimited loans are nearly used up

Kindle Unlimited allows a limited number of loans at a time. Set `above` to a little less than yours.

```yaml
alias: Kindle loans nearly used up
triggers:
  - trigger: numeric_state
    entity_id: sensor.kindle_household_borrowed_now
    above: 17
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: Kindle
      message: "{{ states('sensor.kindle_household_borrowed_now') }} books borrowed. Return one under Borrowed now."
```

## Look for new books every evening

The app reads the whole library once a week. This looks for new books in between.

```yaml
alias: Look for new Kindle books
triggers:
  - trigger: time
    at: "21:00:00"
actions:
  - action: button.press
    target:
      entity_id: button.kindle_household_get_new_books
```

## A card for a dashboard

```yaml
type: entities
title: Kindle
entities:
  - entity: sensor.kindle_ann_next_book_out
  - entity: sensor.kindle_ann_next_release
  - entity: sensor.kindle_ann_nobodys_yet
  - entity: sensor.kindle_ann_paused
  - entity: sensor.kindle_household_borrowed_now
  - entity: button.kindle_household_get_new_books
```
