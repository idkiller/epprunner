# energycase

EnergyPlus epJSON 기반 시나리오 배치 실행 CLI입니다. 원본 epJSON은 직접 수정하지 않고, 각 case마다 `output_root/cases/{case_id}/in.epJSON` 복사본을 만든 뒤 `patch_map`에 정의된 명시적 매핑만 적용합니다. 실행 결과 `eplusout.csv`는 SQLite에 long format으로 저장되어 case 키워드, 변경 옵션, summary metric 기준으로 검색할 수 있습니다.

## 설치

```bash
pip install -e .
```

개발 및 테스트:

```bash
pip install -e ".[dev]"
pytest
```

## Config 작성

YAML config가 필요합니다. 예시는 [examples/config.example.yaml](examples/config.example.yaml)에 있습니다.

필수 항목:

- `project_name`
- `energyplus_exe`
- `base_epjson`
- `epw_file`
- `output_root`
- `sqlite_db`
- `max_workers`
- `baseline`
- `single_variable_sensitivity`
- `operation_scenarios`
- `weather_period_scenarios`

`baseline`은 기준 운전 옵션입니다. 단일 변수 민감도는 baseline에서 변수 하나만 바꾸며, 복합 운전 시나리오는 baseline과 `scenario.changes`를 merge합니다. 대표기간/극한기상 시나리오는 `run_period`와 `recommended_operation_modes`를 조합합니다.

## 실행

```bash
energycase run --config examples/config.example.yaml
```

이미 `SUCCESS`인 case는 기본적으로 재실행하지 않습니다. 다시 실행하려면:

```bash
energycase run --config examples/config.example.yaml --force
```

EnergyPlus는 다음 형태로 실행됩니다.

```bash
energyplus -w weather.epw -d output_root/cases/CASE_ID output_root/cases/CASE_ID/in.epJSON
```

## 검색

```bash
energycase list --db outputs/results.sqlite
energycase search --db outputs/results.sqlite --keyword heatwave
energycase search --db outputs/results.sqlite --case-type sensitivity
energycase search --db outputs/results.sqlite --changed-option cooling_setpoint
energycase search --db outputs/results.sqlite --metric peak_electricity
energycase show --db outputs/results.sqlite --case-id SENS_cooling_setpoint_28
```

## DB 스키마

`projects`: 프로젝트 이름, 원본 epJSON 경로, EPW 경로를 저장합니다.

`cases`: `case_id`, `case_type`, `keywords_json`, `options_json`, `changed_options_json`, `skipped_patches_json`, 입력/출력 경로, 상태, 에러 메시지를 저장합니다.

`case_outputs`: `eplusout.csv`를 long format으로 저장합니다. `Date/Time`은 `timestamp`, 나머지 컬럼은 `output_name`, 값은 `value`입니다.

`case_summary`: config의 `summary_rules` 또는 기본 규칙으로 계산된 summary metric을 저장합니다.

`run_logs`: EnergyPlus stdout/stderr 파일 경로, `eplusout.err` warning/error 요약, ingest warning 등을 저장합니다.

## patch_map 예시

EnergyPlus object 이름과 필드 구조는 건물 모델마다 다릅니다. 이 도구는 자동 추론을 시도하지 않고, config의 `patch_map`으로 명시된 매핑만 수정합니다. 매핑이 없으면 case는 실패하지 않으며 해당 option은 `skipped_patches_json`에 기록됩니다.

```yaml
patch_map:
  cooling_setpoint:
    object_type: Schedule:Compact
    object_names: ["CLG-SETP-SCH"]
    field_path: ["data"]
    strategy: schedule_constant_value
  chilled_water_supply_temp:
    object_type: SetpointManager:Scheduled
    object_names: ["CHW Supply Temp Manager"]
    field_path: ["scheduled_setpoint"]
    strategy: set_value
  run_period:
    object_type: RunPeriod
    object_names: ["Annual"]
    field_path: []
    strategy: set_value
```

지원 strategy:

- `set_value`: 대상 필드 값을 그대로 교체합니다.
- `schedule_constant_value`: 현재는 대상 필드를 상수 값으로 교체합니다. 건물별 Schedule 구조가 다르면 `field_path`를 조정해야 합니다.
- `scale_numeric`: 기존 numeric 값을 배율로 곱합니다.

## Summary Rules

모델마다 output variable 이름이 다르므로 `summary_rules`로 match/aggregation을 지정할 수 있습니다.

```yaml
summary_rules:
  total_electricity:
    match_keywords: ["Electricity:Facility"]
    aggregation: sum
    unit: J
  peak_electricity:
    match_keywords: ["Electricity:Facility"]
    aggregation: max
    unit: J
```

지원 aggregation: `sum`, `max`, `min`, `avg`, `mean`, `max_time`.

## 설계 원칙

- 원본 epJSON은 절대 수정하지 않습니다.
- 모든 case는 `case_id`, `options_json`, `changed_options_json`으로 재현 가능해야 합니다.
- 결과는 LLM/RAG 검색에 유리하도록 SQLite long format과 JSON metadata로 저장합니다.
- patch는 `patch_map` 기반으로 안전하게 수행합니다.
- 한 case가 실패해도 전체 batch는 계속 진행합니다.
