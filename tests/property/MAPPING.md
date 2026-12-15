# Property-test mapping - pipen-board

- Repo: `pipen-board`
- Branch: `property-tests`
- Base: `origin/master`
- Run command: `/home/pwwang/github/pipen-board/.venv/bin/python -m pytest tests/property -p no:cacheprovider -o addopts="" -q`
- Test count: 25

## Tests

### `tests/property/test_defaults_cli_plugin.py::test_log_filter_handles_any_args`

- **Invariant:** PluginNameLogFilter.filter never raises on arbitrary logging record args, returns False for non-int 's' status values, and maps int HTTP status codes 200/304/404/5xx to DEBUG/WARNING/ERROR filtered by logger level.
- **Primary fix:** `41f1dbe34b681164eb06551431c1065fd260d93e`
- **Pre-fix commit:** `7dbe92f6b55002ace389a14ad15addd214362834`
- **Pre-fix buggy behaviour the test should expose:** Non-integer record.args['s'] values caused a TypeError in numeric comparisons instead of being filtered out.
- **Related commits:** `41f1dbe34b681164eb06551431c1065fd260d93e`

### `tests/property/test_defaults_cli_plugin.py::test_plugin_on_proc_start_reports_proc_size`

- **Invariant:** PipenBoardPlugin.on_proc_start reports njobs equal to proc.size (not len(proc.jobs)) for any process and procgroup.
- **Primary fix:** `121abb7455344c6fbdbc9db6f2df214ff799a0a0`
- **Pre-fix commit:** `30ccabef79737d7d779e361b73055099863c9a4c`
- **Pre-fix buggy behaviour the test should expose:** on_proc_start sent len(proc.jobs), which undercounted jobs because not all jobs are initiated at start; proc.size is the actual job count.
- **Related commits:** `121abb7455344c6fbdbc9db6f2df214ff799a0a0`

### `tests/property/test_defaults_cli_plugin.py::test_plugin_connect_handles_nohup_and_foreign_stdin`

- **Invariant:** PipenBoardPlugin._connect degrades to ws=None without raising when stdin is unreadable, selector registration is denied, the selector times out, or stdin is not pipen-board spawn input.
- **Primary fix:** `5e2922a07fc5c1efd2b45304a12afa4e649ab4f6`
- **Pre-fix commit:** `869cbb501893c9b0c6ae2acbaaa85e217c5ac007`
- **Pre-fix buggy behaviour the test should expose:** Running pipen under nohup/without a usable stdin raised selector/permission or stdin errors instead of skipping the websocket connection.
- **Related commits:** `5e2922a07fc5c1efd2b45304a12afa4e649ab4f6`

### `tests/property/test_defaults_cli_plugin.py::test_plugin_on_complete_reports_detection_pages_contract`

- **Invariant:** On completion, reports are reported iff the run succeeded and REPORTS has index.html plus a non-empty pages directory, with the report path equal to the pipeline outdir.
- **Primary fix:** `ff9bef75b7e487ac61d2e3f576dbb2b07d7312ec`
- **Pre-fix commit:** `681e26eda427e865b179bdda777b619eaa43386d`
- **Pre-fix buggy behaviour the test should expose:** Report detection checked the obsolete REPORTS/procs directory rather than REPORTS/pages, misdetecting report availability.
- **Related commits:** `ff9bef75b7e487ac61d2e3f576dbb2b07d7312ec`

### `tests/property/test_defaults_cli_plugin.py::test_plugin_on_complete_reports_path_is_outdir`

- **Invariant:** When completion detects a valid report build, the reported REPORTS path is the outdir parent of REPORTS rather than the REPORTS directory itself.
- **Primary fix:** `ff2cc1c28f17157d2ee2947b39392d8bcd39bcbc`
- **Pre-fix commit:** `f40401b8b2f9e708ea044d33a6d5a4daee48813c`
- **Pre-fix buggy behaviour the test should expose:** on_complete sent the wrong report path (the REPORTS directory instead of its outdir parent) after a successful run.
- **Related commits:** `ff2cc1c28f17157d2ee2947b39392d8bcd39bcbc`

### `tests/property/test_defaults_cli_plugin.py::test_cli_parse_args_signature_and_split`

- **Invariant:** PipenCliBoardPlugin.parse_args accepts (known_parsed, unparsed_argv), splits sys.argv at the first '--' into parser args and pipeline_args, and normalizes workdir/schema_dir to PanPath.
- **Primary fix:** `4178eb7c106c1339441dac21be0032d1e56b4a11`
- **Pre-fix commit:** `9ea6b547218aade03427de12ab76030443c2f875`
- **Pre-fix buggy behaviour the test should expose:** parse_args had an incompatible signature for the CLI hook and did not reliably expose normalized workdir/schema_dir and split pipeline arguments.
- **Related commits:** `4178eb7c106c1339441dac21be0032d1e56b4a11`, `26ed91f0d3b3071a2797185e867fb93e74879981`

### `tests/property/test_defaults_cli_plugin.py::test_cli_dev_logger_level`

- **Invariant:** In exec_command, 'auto' loglevel selects DEBUG iff --dev else INFO, while explicit loglevels map to their upper-case logging levels independent of --dev.
- **Primary fix:** `463a32cd04a91eb77de553fefac344a771e1dfe3`
- **Pre-fix commit:** `87c623a93fe4e4d61fa058abb6b2db645bcd4858`
- **Pre-fix buggy behaviour the test should expose:** The --dev flag did not raise logger level to DEBUG under auto loglevel.
- **Related commits:** `463a32cd04a91eb77de553fefac344a771e1dfe3`

### `tests/property/test_defaults_cli_plugin.py::test_cli_quart_reloader_delegation`

- **Invariant:** Under quart>=0.23 dev mode, the parent process delegates to run_reloader and returns before get_app, while the QUART_RUN_MAIN=true child serves the app without calling run_reloader.
- **Primary fix:** `effe3b6502ed744d9444512ad274d15b89783373`
- **Pre-fix commit:** `f9143ae26b95c3d2ee8ff26d7f3bc059bc21cd6c`
- **Pre-fix buggy behaviour the test should expose:** The CLI imported the removed quart restart API and did not support the quart>=0.23 run_reloader parent/child lifecycle.
- **Related commits:** `effe3b6502ed744d9444512ad274d15b89783373`

### `tests/property/test_defaults_cli_plugin.py::test_defaults_logger_isolated_from_pipen_file_logger`

- **Invariant:** The board CLI logger is an independent logging.Logger named 'pipen-board' with a RichHandler, distinct from pipen's 'pipen.board' file logger.
- **Primary fix:** `28d9e1b2c11fc1835456bd6def2930973864e4f5`
- **Pre-fix commit:** `6f0642bc85afed1db43a0d62aa3133e3e64a1c6a`
- **Pre-fix buggy behaviour the test should expose:** The board plugin shared pipen's file logger so log2file logs were overwritten by plugin terminal logging.
- **Related commits:** `28d9e1b2c11fc1835456bd6def2930973864e4f5`

### `tests/property/test_data_manager.py::test_config_data_captures_outdir_value`

- **Invariant:** Pipeline config data always captures the pipeline outdir as str(pipeline.outdir), including cloud-style paths, rather than leaving it None.
- **Primary fix:** `e12d3dc2b03802fdefea2bbfcbe5caa2d0fce292`
- **Pre-fix commit:** `05bd3798239a059708f2e9128f60f2446bd497a5`
- **Pre-fix buggy behaviour the test should expose:** The outdir option value was left as None instead of capturing str(pipeline.outdir), losing cloud/outdir locations.
- **Related commits:** `e12d3dc2b03802fdefea2bbfcbe5caa2d0fce292`

### `tests/property/test_data_manager.py::test_config_data_includes_name_default_and_value`

- **Invariant:** Pipeline config data always includes the PIPELINE_OPTIONS name entry with type str, default pipeline.name, readonly True, and value/placeholder equal to override name or pipeline.name.
- **Primary fix:** `53ff99a41e8c49577ef107342e9f0c09770f4821`
- **Pre-fix commit:** `0ce0f6b17f5c08de8a503af76b8d5d44c0d299b1`
- **Pre-fix buggy behaviour the test should expose:** The name option was not included with a concrete default/value in generated config data/TOML.
- **Related commits:** `53ff99a41e8c49577ef107342e9f0c09770f4821`

### `tests/property/test_data_manager.py::test_config_data_additional_overrides_nested`

- **Invariant:** Additional config merged into pipeline config recursively overrides matching loaded values while preserving untouched base keys.
- **Primary fix:** `beba03a184768c8be811fea7b15f311f55453ad4`
- **Pre-fix commit:** `87b8e2d97b31135cc0291e4fff77e7bc47434c20`
- **Pre-fix buggy behaviour the test should expose:** Additional configuration did not override matching loaded pipeline configuration values.
- **Related commits:** `beba03a184768c8be811fea7b15f311f55453ad4`

### `tests/property/test_data_manager.py::test_config_data_single_process_args_flatten_policy`

- **Invariant:** Pipeline config adds the args_flatten plugin option only when configured True or when unset on a single-process pipeline, with bool/True/default/readonly metadata.
- **Primary fix:** `2456aad8de68c5a25ed8ae81ac9137f1f859f500`
- **Pre-fix commit:** `3569f9a3814bf3c5880fffb9859f802957b13938`
- **Pre-fix buggy behaviour the test should expose:** Single-process pipelines did not get the args_flatten option, so their arguments were not taken to run.
- **Related commits:** `2456aad8de68c5a25ed8ae81ac9137f1f859f500`

### `tests/property/test_data_manager.py::test_config_data_procgroup_ns_arguments`

- **Invariant:** ProcGroup annotation arguments preserve nested ns option structure and per-term type/value instead of being overwritten by ProcGroup.DEFAULTS.
- **Primary fix:** `2e55738f5e89cd545f0bf7a5f94d1bae776ebb11`
- **Pre-fix commit:** `cdb7bc6aee518d70b2476a0f2ea1b4ea1a5f4fdb`
- **Pre-fix buggy behaviour the test should expose:** ProcGroup argument parsing overwrote parsed ns option dicts with ProcGroup.DEFAULTS.get(arg), losing nested ns structure.
- **Related commits:** `2e55738f5e89cd545f0bf7a5f94d1bae776ebb11`

### `tests/property/test_data_manager.py::test_get_prev_run_outdir_string_path`

- **Invariant:** DataManager._get_prev_run resolves a string outdir from config as a PanPath and captures diagram.svg and REPORTS when REPORTS/pages contains *.js files.
- **Primary fix:** `cad17fe743c8ad3ebbf754ff68b47ce506af2cd3`
- **Pre-fix commit:** `0c5579c64faa7cd35989700e7b7250a87739eb0f`
- **Pre-fix buggy behaviour the test should expose:** A configured outdir string was not converted to a path object, so joining REPORTS/diagram paths failed.
- **Related commits:** `cad17fe743c8ad3ebbf754ff68b47ce506af2cd3`

### `tests/property/test_data_manager.py::test_config_data_worker_serializes_errors`

- **Invariant:** The config-data worker subprocess always sends and closes its pipe, serializing any exception or JSON failure as a JSON {'error': ...} payload and normal results as JSON data.
- **Primary fix:** `68f8df05d89829b9b64d9ba8f988918bf80a23f6`
- **Pre-fix commit:** `d7f328a60cd2b4f3a0a1e82073e3627828677859`
- **Pre-fix buggy behaviour the test should expose:** An exception or serialization failure in the config-data child process left the pipe without a response instead of sending a JSON error payload.
- **Related commits:** `68f8df05d89829b9b64d9ba8f988918bf80a23f6`

### `tests/property/test_data_manager.py::test_data_manager_get_data_response_contract`

- **Invariant:** DataManager.get_data reports runStarted matching the running state (never isRunning) and returns config/run data after applying the preset.
- **Primary fix:** `f40401b8b2f9e708ea044d33a6d5a4daee48813c`
- **Pre-fix commit:** `80a22cd10939b823694cbeb6e4000b2ede74de45`
- **Pre-fix buggy behaviour the test should expose:** get_data returned the stale isRunning response key instead of the runStarted contract consumed by the frontend.
- **Related commits:** `f40401b8b2f9e708ea044d33a6d5a4daee48813c`

### `tests/property/test_data_manager.py::test_on_complete_sets_finished_and_stops_running`

- **Invariant:** DataManager.on_complete parses dict or JSON data, captures REPORTS when present, sets running False and FINISHED True, and broadcasts the final state.
- **Primary fix:** `d8bf52d52896226c4623a678cfdd67f0397e3539`
- **Pre-fix commit:** `329e3cf8539982f2030aff220ddcfe21aa82fbfa`
- **Pre-fix buggy behaviour the test should expose:** Pipeline completion/running-control state was not reset consistently after the pipeline finished.
- **Related commits:** `d8bf52d52896226c4623a678cfdd67f0397e3539`

### `tests/property/test_data_manager.py::test_stop_pipeline_when_not_running`

- **Invariant:** DataManager.stop_pipeline returns ok False with a message and leaves state untouched when no pipeline is running.
- **Primary fix:** `9b6a80584c3497b978eb912f787f5afadbfea32d`
- **Pre-fix commit:** `61f121b103074338c1a62558a57b3a9d5816b2aa`
- **Pre-fix buggy behaviour the test should expose:** The stop/re-run pipeline API lacked the non-running guard returning ok False.
- **Related commits:** `9b6a80584c3497b978eb912f787f5afadbfea32d`

### `tests/property/test_data_manager.py::test_stop_pipeline_terminates_process_tree`

- **Invariant:** DataManager.stop_pipeline sends SIGINT and terminates/kills every child process and the parent while tolerating already-gone processes, then marks running False and FINISHED error.
- **Primary fix:** `5449b0a820c6b3bf37614f66ecd9aa1ccc8ed865`
- **Pre-fix commit:** `81bed44ae349da00bf136cb2954f0c389153e846`
- **Pre-fix buggy behaviour the test should expose:** Stopping a running pipeline did not reliably terminate its child process tree or handle vanished processes.
- **Related commits:** `5449b0a820c6b3bf37614f66ecd9aa1ccc8ed865`, `ec9958eab0d730dabc16a167bee81442b64ccfa8`

### `tests/property/test_runtime_api.py::test_additional_gh_url_strict_validation`

- **Invariant:** Loading a gh:// additional config whose path does not have user/repo/file_path raises ValueError 'Invalid gh:// URL' before any network retrieval.
- **Primary fix:** `d787e27a285f039219b888f497913a407e7771cc`
- **Pre-fix commit:** `d00377b0231ed76baa37d2891c13808e70fd1c83`
- **Pre-fix buggy behaviour the test should expose:** Malformed gh:// additional URLs were not strictly validated before resolving the GitHub URL.
- **Related commits:** `d787e27a285f039219b888f497913a407e7771cc`

### `tests/property/test_runtime_api.py::test_run_pipeline_early_failure`

- **Invariant:** DataManager.run_pipeline tolerates stdin write RuntimeError from an early-exiting process, captures all stdout chunks, and sets FINISHED True for exit 0 or 'error' otherwise while clearing running.
- **Primary fix:** `a3e28d01c6f8c00b7558026497effae5838137c0`
- **Pre-fix commit:** `5ecb9c48e8aeca8099cabdc9ef84791a1b67894d`
- **Pre-fix buggy behaviour the test should expose:** A command that failed/exited before reading stdin raised RuntimeError on stdin write instead of being handled and finishing with an error state.
- **Related commits:** `a3e28d01c6f8c00b7558026497effae5838137c0`

### `tests/property/test_runtime_api.py::test_job_tree_matches_job_directory`

- **Invariant:** The job tree API returns a preorder-id tree matching exactly the files of workdir/name/proc/job, with correct full paths and children only on directories, and [] for a missing job directory.
- **Primary fix:** `3569f9a3814bf3c5880fffb9859f802957b13938`
- **Pre-fix commit:** `1cbe283a72dafc27be7a1be1bd8ebf719c464754`
- **Pre-fix buggy behaviour the test should expose:** The job file-tree API resolved/returned the wrong files for the requested job directory.
- **Related commits:** `3569f9a3814bf3c5880fffb9859f802957b13938`

### `tests/property/test_runtime_api.py::test_run_endpoint_prevents_concurrent_runs`

- **Invariant:** POST /api/run refuses to schedule a pipeline with ok False and an already-running message while data_manager.running is truthy, and returns ok True otherwise.
- **Primary fix:** `afa5258456fcc1129ee5787bb2661eb62fb725e7`
- **Pre-fix commit:** `b3d1bb619f3bf5f6a710bc91f11ba26a02941e89`
- **Pre-fix buggy behaviour the test should expose:** POST /api/run allowed starting a second pipeline while one was already running instead of returning an error.
- **Related commits:** `afa5258456fcc1129ee5787bb2661eb62fb725e7`

### `tests/property/test_runtime_api.py::test_rerun_endpoint_requires_command_and_reschedules`

- **Invariant:** POST /api/pipeline/rerun returns ok False with an error when data_manager._command is unset, and returns ok True when a command is available to rerun.
- **Primary fix:** `e05afac585c67591698432ed5116178313605c17`
- **Pre-fix commit:** `7f9c47ea4830820bf58f5dca8ca9105b147fc81b`
- **Pre-fix buggy behaviour the test should expose:** After a server restart _command is unset, yet rerun did not guard/reject the invalid rerun request.
- **Related commits:** `e05afac585c67591698432ed5116178313605c17`

## Commits

| sha | date | module | kind | subject | test / reason |
|---|---|---|---|---|---|
| `effe3b6502ed744d9444512ad274d15b89783373` | 2026-10-08 | `pipen_board/cli.py` | code | fix: enhance PipenCliBoardPlugin to support reloader behavior for quart >= 0.23 | `tests/property/test_defaults_cli_plugin.py::test_cli_quart_reloader_delegation` |
| `121abb7455344c6fbdbc9db6f2df214ff799a0a0` | 2025-12-16 | `pipen_board/plugin.py` | code | fix: update njobs calculation to use proc.size instead of len(proc.jobs), since on_proc_start doesn't have all jobs initiated | `tests/property/test_defaults_cli_plugin.py::test_plugin_on_proc_start_reports_proc_size` |
| `4178eb7c106c1339441dac21be0032d1e56b4a11` | 2025-11-14 | `pipen_board/cli.py` | code | fix: update parse_args method signature to include known_parsed and unparsed_argv | `tests/property/test_defaults_cli_plugin.py::test_cli_parse_args_signature_and_split` |
| `ff9bef75b7e487ac61d2e3f576dbb2b07d7312ec` | 2025-07-29 | `pipen_board/plugin.py` | code | fix: update reports directory check in PipenBoardPlugin | `tests/property/test_defaults_cli_plugin.py::test_plugin_on_complete_reports_detection_pages_contract` |
| `e12d3dc2b03802fdefea2bbfcbe5caa2d0fce292` | 2025-03-04 | `pipen_board/data_manager.py` | code | fix: fix cloud outdir not being captured | `tests/property/test_data_manager.py::test_config_data_captures_outdir_value` |
| `78be17fb1df0ee8c3e1cead9d819902bd8f856ee` | 2024-06-18 | `-` | noncode | deps: Update frontend dependencies and fix crossorigin issue in index.html | frontend dependency/build and index.html crossorigin fix only - no Python library runtime surface |
| `68f8df05d89829b9b64d9ba8f988918bf80a23f6` | 2024-01-12 | `pipen_board/data_manager.py` | code | fix: pop error in subprocess while try to retrieve configuration data | `tests/property/test_data_manager.py::test_config_data_worker_serializes_errors` |
| `41f1dbe34b681164eb06551431c1065fd260d93e` | 2023-11-20 | `pipen_board/defaults.py` | code | Fix PluginNameLogFilter bug when record.args["s"] is not an integer | `tests/property/test_defaults_cli_plugin.py::test_log_filter_handles_any_args` |
| `02009ff8a11b27a2c43a64e038bf171609e37ebc` | 2023-10-27 | `-` | noncode | Fix error when setting up plugin options | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `34b7859f9d3d945d8065a86732a977672d3045de` | 2023-10-22 | `pipen_board/data_manager.py` | code | Fix linting | linting/style only - no runtime change |
| `91f6dc64ad5607f1ccf11617a9e9c266a617b56b` | 2023-10-17 | `-` | noncode | Fix a bug when adding plugin options to procs while they are empty for pipeline | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `8e5349f9cbb66d79f246f474f019e31b4471c924` | 2023-10-17 | `-` | noncode | Fix ignore procgroup-linked arguments when it's empty string and pgarg is null or undefined | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `7c19707a4578b54868913ea7592152c6d336bf10` | 2023-10-17 | `-` | noncode | Fix converting empty string to 0 with auto type | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `6d05d021ba9239d52a54257c4d8ad8ac7449eb25` | 2023-10-17 | `example/example.py` | code | Fix redundant arguments in exported toml linked to procgroup arguments | example pipeline script and frontend assets only - no library runtime change |
| `f317ae918036a209c3cbdf5a6430a3625f8127ae` | 2023-10-17 | `example/example.py` | code | Fix unnecessary update of bound procgroup values | example pipeline script and frontend assets only - no library runtime change |
| `bca4368868c732cb35a88f6f442be66052e0680f` | 2023-09-01 | `-` | noncode | 💄 Fix run/stop button blocks the process list on the left side in running tab | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `09e2bb73ecea01f85826faa038192de8ca5d780f` | 2023-08-29 | `-` | noncode | 🐛 Fix load config from generated TOML | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `f954d39db378cfbaf37fd981454d34a93a708ce9` | 2023-08-08 | `-` | noncode | 🐛 Fix setting plugin_opts when no preset plugin_opts | example TOML and frontend assets only - no Python library runtime surface |
| `5e2922a07fc5c1efd2b45304a12afa4e649ab4f6` | 2023-07-29 | `pipen_board/plugin.py` | code | Fix error when pipen running with nohup | `tests/property/test_defaults_cli_plugin.py::test_plugin_connect_handles_nohup_and_foreign_stdin` |
| `c9318dd18fff0efbec08ab323507424fa2c8d85e` | 2023-07-28 | `-` | noncode | 🐛 Fix error when switch to TOML for arrays for json options | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `7b664d72ba8b37535e371b8cf0eecc4768381787` | 2023-07-28 | `-` | noncode | 🎨 Click description area to stick it before window loses focus (#18) | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `778c340cc3df07cbb329fbfd9deb5af93cacc479` | 2023-07-25 | `-` | noncode | 🐛 Stick descript even when browser loses focus (#18) | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `78ed29e2f4ab4fdb0f84d1dc5d36f35db4d858cf` | 2023-07-25 | `-` | noncode | 🎨 Highlight only job.* files (#16) | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `549f4e7cbfd3e4481c243242ceb7d3a8562636c6` | 2023-07-25 | `-` | noncode | 💄 Make Textareas expandable horizontally (#19) | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `9bdd9ce1fdffb93508877bef5109df749a7f1a09` | 2023-07-25 | `example/example.py` | code | ✨ Allow using toml format for json input (#20) | example pipeline script and frontend assets only - no library runtime change |
| `d787e27a285f039219b888f497913a407e7771cc` | 2023-07-24 | `pipen_board/data_manager.py` | code | 🐛 Strict checking for --additional from github (#17) | `tests/property/test_runtime_api.py::test_additional_gh_url_strict_validation` |
| `d00377b0231ed76baa37d2891c13808e70fd1c83` | 2023-07-20 | `-` | noncode | 🎨 Align the job list in running tab #15 | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `0bd134591f6b557a2050da8999ad7a6b59932398` | 2023-07-20 | `-` | noncode | 🐛 Fix websocket connection over https | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `8a051d17cb26d32fd1bb1546699d8e48607f8c9e` | 2023-07-20 | `-` | noncode | 🐛 Adjust history list table (#14) | frontend Svelte/CSS assets and dependency metadata only - no Python library runtime surface |
| `00ee15d5e815a7ca437364e599568155d2cfd319` | 2023-06-29 | `-` | noncode | 💄 Fix gap of the bottom of the file preview | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `4092831702928eb86eda95ed4c94ea827a77f9fa` | 2023-06-27 | `-` | noncode | 💄 Fix image not contained in preview | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `dd605262527aa54be5e14702bbfcb605d0f8af83` | 2023-06-26 | `-` | noncode | 🐛 Fix ui when both pgarg and readonly set for options | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `e05afac585c67591698432ed5116178313605c17` | 2023-06-24 | `pipen_board/quart_app.py` | code | 🚑 Fix re-run after server restarts | `tests/property/test_runtime_api.py::test_rerun_endpoint_requires_command_and_reschedules` |
| `a3e28d01c6f8c00b7558026497effae5838137c0` | 2023-06-22 | `pipen_board/data_manager.py` | code | 🐛 Fix when command fails early | `tests/property/test_runtime_api.py::test_run_pipeline_early_failure` |
| `cad17fe743c8ad3ebbf754ff68b47ce506af2cd3` | 2023-06-22 | `pipen_board/data_manager.py` | code | 🚑 Fix outdir not converted to Path when was given | `tests/property/test_data_manager.py::test_get_prev_run_outdir_string_path` |
| `33ace7a2fc7b7f0ae68628b4ea5e8453970ba194` | 2023-06-22 | `-` | noncode | 🐛 Fix saveas not working when no changes | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `6a03d62675561b28245e9420153976edc26c5d9a` | 2023-06-19 | `-` | noncode | ✏️ Fix messages when creating new instances | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `ff2cc1c28f17157d2ee2947b39392d8bcd39bcbc` | 2023-06-19 | `pipen_board/plugin.py` | code | 🚑 Fix report path when run finishes | `tests/property/test_defaults_cli_plugin.py::test_plugin_on_complete_reports_path_is_outdir` |
| `f40401b8b2f9e708ea044d33a6d5a4daee48813c` | 2023-06-19 | `pipen_board/data_manager.py` | code | 0.6.0 (#13) | `tests/property/test_data_manager.py::test_data_manager_get_data_response_contract` |
| `beba03a184768c8be811fea7b15f311f55453ad4` | 2023-06-15 | `pipen_board/data_manager.py` | code | ✨ Allow additional config to override loaded config (#9) | `tests/property/test_data_manager.py::test_config_data_additional_overrides_nested` |
| `8fec3092cdb437819cf21232ccafc175a44143bb` | 2023-06-14 | `-` | noncode | 💄 Fix scrollbar for large dimension of file in preview | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `53ff99a41e8c49577ef107342e9f0c09770f4821` | 2023-06-13 | `pipen_board/data_manager.py` | code | 🚑 Fix name not included in config toml | `tests/property/test_data_manager.py::test_config_data_includes_name_default_and_value` |
| `a65dc06d681a24e2dc90bb7b85c106ebe3c502bd` | 2023-06-12 | `-` | noncode | 🐛 Fix error not removed from store for some options | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `258bb0325e15be91cd808fb17a371b34a0946361` | 2023-06-07 | `example/example.py` | code | 🐛 Fix hidden processes not show correctly | example pipeline script and frontend assets only - no library runtime change |
| `2e55738f5e89cd545f0bf7a5f94d1bae776ebb11` | 2023-06-02 | `pipen_board/data_manager.py` | code | 🐛 Fix ns options of ProcGroup arguments not being parsed correctly | `tests/property/test_data_manager.py::test_config_data_procgroup_ns_arguments` |
| `0a837bc8b94002f7be61a91ee43020b6cc62171c` | 2023-06-02 | `example/example.py` | code | 💄 Fix the item width of the choice options | example pipeline script and frontend assets only - no library runtime change |
| `bcb194c92177e3d007a695584307451a428c7319` | 2023-06-01 | `-` | noncode | 🐛 Fix error indicator in configuration sidebar stays in running tab | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `afa5258456fcc1129ee5787bb2661eb62fb725e7` | 2023-06-01 | `pipen_board/quart_app.py` | code | 🐛 Fix when pipeline fails to start and prevent running pipeline when the pipeline is already running (#7) | `tests/property/test_runtime_api.py::test_run_endpoint_prevents_concurrent_runs` |
| `64b886b2a95b15ab3b10a2670f44a03461babf3c` | 2023-05-30 | `pipen_board/data_manager.py` | code | 🐛 Fix data manager boolean evaluation in use_cached check | use_cached parameter and its boolean check were removed in the 0.6.0 data-manager refactor; no current runtime surface to test |
| `d8bf52d52896226c4623a678cfdd67f0397e3539` | 2023-05-26 | `pipen_board/data_manager.py` | code | 🐛 Fix pipeline running control | `tests/property/test_data_manager.py::test_on_complete_sets_finished_and_stops_running` |
| `463a32cd04a91eb77de553fefac344a771e1dfe3` | 2023-05-25 | `pipen_board/data_manager.py` | code | 🐛 Fix logger level with --dev | `tests/property/test_defaults_cli_plugin.py::test_cli_dev_logger_level` |
| `2456aad8de68c5a25ed8ae81ac9137f1f859f500` | 2023-05-24 | `pipen_board/data_manager.py` | code | 🐛 Fix arguments not taken to run for single process (#6) | `tests/property/test_data_manager.py::test_config_data_single_process_args_flatten_policy` |
| `3569f9a3814bf3c5880fffb9859f802957b13938` | 2023-05-24 | `pipen_board/apis.py` | code | 🐛 Fix wrong file retrieved from file tree of jobs (#4) | `tests/property/test_runtime_api.py::test_job_tree_matches_job_directory` |
| `188cfb8e6066956d6edca625470a77893f3f8422` | 2023-05-23 | `-` | noncode | ✨ Allow reloading job tree (#2) | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `ec9958eab0d730dabc16a167bee81442b64ccfa8` | 2023-05-23 | `pipen_board/data_manager.py` | code | 🔧 Refactor process termination code and fix bugs | `tests/property/test_data_manager.py::test_stop_pipeline_terminates_process_tree` |
| `28d9e1b2c11fc1835456bd6def2930973864e4f5` | 2023-05-23 | `pipen_board/defaults.py` | code | 🐛 Fix log2file logs being overwritten by this plugin (#5) | `tests/property/test_defaults_cli_plugin.py::test_defaults_logger_isolated_from_pipen_file_logger` |
| `5449b0a820c6b3bf37614f66ecd9aa1ccc8ed865` | 2023-05-23 | `pipen_board/data_manager.py` | code | 🐛 Fix child process termination in data manager | `tests/property/test_data_manager.py::test_stop_pipeline_terminates_process_tree` |
| `9b6a80584c3497b978eb912f787f5afadbfea32d` | 2023-05-11 | `pipen_board/data_manager.py` | code | 🎨 Allow re-run and stop the pipeline (#1) | `tests/property/test_data_manager.py::test_stop_pipeline_when_not_running` |
| `4bfb0b2bad8ae9e8bdcb95628803d47cef048ef2` | 2023-04-18 | `pipen_board/__init__.py` | code | ♻️ Fix `from_pipen_board` function not returning | from_pipen_board helper was removed in a later package refactor; no current public API surface to test |
| `a1d90cc9e430f228b7a4ec222c479fba915a6c59` | 2023-04-18 | `-` | noncode | 🐛 Fix descriptions of process and running options not showing | frontend Svelte/CSS/JS assets only - no Python library runtime surface |
| `26ed91f0d3b3071a2797185e867fb93e74879981` | 2023-04-17 | `pipen_board/data_manager.py` | code | 🐛 Fix workdir not set when getting config data | `tests/property/test_defaults_cli_plugin.py::test_cli_parse_args_signature_and_split` |
| `37c68f57e78889b59cb24c3ee52795ed375fba99` | 2023-04-17 | `-` | noncode | 🐛 Fix frontend/build not included in package | packaging/CI build configuration only - no runtime code |
| `2a4a3525310d84e2fea4747a5e8a3224b9292530` | 2023-04-17 | `-` | noncode | 💚 Fix python version in CI | CI workflow configuration only - no runtime code |
| `a0de38dc5c95bc0618c63ddbc4423079727dca32` | 2023-04-17 | `-` | noncode | 🐛 Fix error persist for input options when input cleared | frontend Svelte/CSS/JS assets only - no Python library runtime surface |

## New bugs discovered

While writing these tests a bug in the current code was found and is documented with a minimal reproducer in `tests/property/NEW_BUGS.md`; library code was not patched here:

- 1. `parse_args()` discards the result of `expanduser()` for workdir and schema_dir

## Pre-fix verification (parent run)

Each test's `pre_fix_commit` was checked out in a temporary git worktree, `tests/property/` was copied there, and the test was run with the repository venv (`PYTHONPATH=<worktree>`). "failed" = an assertion failed on pre-fix code; "errored" = collection/import error because a symbol or API used by the test did not exist yet at the pre-fix commit. Raw results: `tests/property/verification.json`.

| test nodeid | pre-fix commit | result at pre-fix | observed |
|---|---|---|---|
| `tests/property/test_defaults_cli_plugin.py::test_log_filter_handles_any_args` | `7dbe92f6b55002ace389a14ad15addd214362834` | failed (assertion) at pre-fix | E   simplug.NoSuchHookSpec: on_job_running |
| `tests/property/test_defaults_cli_plugin.py::test_plugin_on_proc_start_reports_proc_size` | `30ccabef79737d7d779e361b73055099863c9a4c` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |
| `tests/property/test_defaults_cli_plugin.py::test_plugin_connect_handles_nohup_and_foreign_stdin` | `869cbb501893c9b0c6ae2acbaaa85e217c5ac007` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 2.44s |
| `tests/property/test_defaults_cli_plugin.py::test_plugin_on_complete_reports_detection_pages_contract` | `681e26eda427e865b179bdda777b619eaa43386d` | failed (assertion) at pre-fix | E       succeeded=False,  # or any other generated value |
| `tests/property/test_defaults_cli_plugin.py::test_plugin_on_complete_reports_path_is_outdir` | `f40401b8b2f9e708ea044d33a6d5a4daee48813c` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 0.36s |
| `tests/property/test_defaults_cli_plugin.py::test_cli_parse_args_signature_and_split` | `9ea6b547218aade03427de12ab76030443c2f875` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |
| `tests/property/test_defaults_cli_plugin.py::test_cli_dev_logger_level` | `87c623a93fe4e4d61fa058abb6b2db645bcd4858` | failed (assertion) at pre-fix | 1 failed, 2 warnings in 0.20s |
| `tests/property/test_defaults_cli_plugin.py::test_cli_quart_reloader_delegation` | `f9143ae26b95c3d2ee8ff26d7f3bc059bc21cd6c` | failed (assertion) at pre-fix | Error: cannot import name 'restart' from 'quart.utils' (/home/pwwang/github/pipen-board/.venv/lib/python3.14/site-packages/quart/utils.py) |
| `tests/property/test_defaults_cli_plugin.py::test_defaults_logger_isolated_from_pipen_file_logger` | `6f0642bc85afed1db43a0d62aa3133e3e64a1c6a` | failed (assertion) at pre-fix | E   simplug.NoSuchHookSpec: on_job_running |
| `tests/property/test_data_manager.py::test_config_data_captures_outdir_value` | `05bd3798239a059708f2e9128f60f2446bd497a5` | failed (assertion) at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_data_manager.py::test_config_data_includes_name_default_and_value` | `0ce0f6b17f5c08de8a503af76b8d5d44c0d299b1` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.29s |
| `tests/property/test_data_manager.py::test_config_data_additional_overrides_nested` | `87b8e2d97b31135cc0291e4fff77e7bc47434c20` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.44s |
| `tests/property/test_data_manager.py::test_config_data_single_process_args_flatten_policy` | `3569f9a3814bf3c5880fffb9859f802957b13938` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 0.39s |
| `tests/property/test_data_manager.py::test_config_data_procgroup_ns_arguments` | `cdb7bc6aee518d70b2476a0f2ea1b4ea1a5f4fdb` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.01s |
| `tests/property/test_data_manager.py::test_get_prev_run_outdir_string_path` | `0c5579c64faa7cd35989700e7b7250a87739eb0f` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.19s |
| `tests/property/test_data_manager.py::test_config_data_worker_serializes_errors` | `d7f328a60cd2b4f3a0a1e82073e3627828677859` | failed (assertion) at pre-fix | E   Failing test case: test_config_data_worker_serializes_errors( |
| `tests/property/test_data_manager.py::test_data_manager_get_data_response_contract` | `80a22cd10939b823694cbeb6e4000b2ede74de45` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.72s |
| `tests/property/test_data_manager.py::test_on_complete_sets_finished_and_stops_running` | `329e3cf8539982f2030aff220ddcfe21aa82fbfa` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.45s |
| `tests/property/test_data_manager.py::test_stop_pipeline_when_not_running` | `61f121b103074338c1a62558a57b3a9d5816b2aa` | failed (assertion) at pre-fix | E   simplug.NoSuchHookSpec: on_job_running |
| `tests/property/test_data_manager.py::test_stop_pipeline_terminates_process_tree` | `81bed44ae349da00bf136cb2954f0c389153e846` | failed (assertion) at pre-fix | E   simplug.NoSuchHookSpec: on_job_running |
| `tests/property/test_runtime_api.py::test_additional_gh_url_strict_validation` | `d00377b0231ed76baa37d2891c13808e70fd1c83` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 0.57s |
| `tests/property/test_runtime_api.py::test_run_pipeline_early_failure` | `5ecb9c48e8aeca8099cabdc9ef84791a1b67894d` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 1.10s |
| `tests/property/test_runtime_api.py::test_job_tree_matches_job_directory` | `1cbe283a72dafc27be7a1be1bd8ebf719c464754` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 0.71s |
| `tests/property/test_runtime_api.py::test_run_endpoint_prevents_concurrent_runs` | `b3d1bb619f3bf5f6a710bc91f11ba26a02941e89` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 0.38s |
| `tests/property/test_runtime_api.py::test_rerun_endpoint_requires_command_and_reschedules` | `7f9c47ea4830820bf58f5dca8ca9105b147fc81b` | failed (assertion) at pre-fix | 1 failed, 4 warnings in 0.45s |

Summary: 25 mapped tests; failed (assertion): 25.
