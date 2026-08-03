use std::{
    fs,
    path::{Path, PathBuf},
    process::ExitCode,
    time::Instant,
};

use anyhow::{Context, Result, bail};
use clap::{Parser, Subcommand, error::ErrorKind};
use constraintguard_core::{
    AnalysisOptions, ConstraintGraph, OpenMmAnalysisInput, analyze_graph,
    analyze_graph_with_openmm_context,
};
use serde_json::Value;

const DEMO_RESULT: &str = include_str!("../../../fixtures/demo/impossible-triangle.result.json");
const RESULT_VERSION: &str = "constraintguard-diagnostic-v0";
const EXIT_PASS: u8 = 0;
const EXIT_WARNING: u8 = 10;
const EXIT_FAILURE: u8 = 20;
const EXIT_INPUT: u8 = 30;
const EXIT_INTERNAL: u8 = 70;

#[derive(Debug, Parser)]
#[command(
    version,
    about = "ConstraintGuard native exact-analysis command surface"
)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Debug, Subcommand)]
enum Command {
    /// Analyze one normalized constraint graph with the shared exact Rust core.
    AnalyzeGraph {
        /// Frozen constraint-graph-v0 JSON.
        input: PathBuf,
        /// Diagnostic JSON destination. Omit to write to stdout.
        #[arg(short, long)]
        output: Option<PathBuf>,
        /// Caller-owned run identifier included in diagnostic provenance.
        #[arg(long)]
        run_id: String,
        /// Caller-owned RFC 3339 timestamp included in diagnostic provenance.
        #[arg(long)]
        created_at: String,
    },
    /// Analyze one versioned `OpenMM` graph/context input with the shared Rust core.
    AnalyzeOpenMmInput {
        /// constraintguard-openmm-analysis-input-v0 JSON.
        input: PathBuf,
        /// Diagnostic JSON destination. Omit to write to stdout.
        #[arg(short, long)]
        output: Option<PathBuf>,
        /// Caller-owned run identifier included in diagnostic provenance.
        #[arg(long)]
        run_id: String,
        /// Caller-owned RFC 3339 timestamp included in diagnostic provenance.
        #[arg(long)]
        created_at: String,
    },
    /// Print the frozen demo diagnostic.
    PrintDemo,
    /// Check that a diagnostic is JSON with the frozen v0 result envelope.
    ValidateResult { document: PathBuf },
}

fn validate_result(document: &str) -> Result<Value> {
    let value: Value = serde_json::from_str(document).context("diagnostic is not valid JSON")?;
    let version = value
        .get("schema_version")
        .and_then(Value::as_str)
        .context("diagnostic has no string schema_version")?;
    if version != RESULT_VERSION {
        bail!("unsupported diagnostic schema_version: {version}");
    }
    Ok(value)
}

#[derive(Debug)]
enum CommandError {
    Input(String),
    Internal(String),
}

fn write_output(output: Option<&Path>, payload: &str) -> Result<(), CommandError> {
    if let Some(path) = output {
        if let Some(parent) = path.parent()
            && !parent.as_os_str().is_empty()
        {
            fs::create_dir_all(parent).map_err(|error| {
                CommandError::Internal(format!(
                    "could not create output directory {}: {error}",
                    parent.display()
                ))
            })?;
        }
        fs::write(path, payload).map_err(|error| {
            CommandError::Internal(format!("could not write {}: {error}", path.display()))
        })
    } else {
        print!("{payload}");
        Ok(())
    }
}

fn analyze_graph_command(
    input: &Path,
    output: Option<&Path>,
    run_id: &str,
    created_at: &str,
) -> Result<u8, CommandError> {
    if run_id.is_empty() {
        return Err(CommandError::Input("run id must not be empty".into()));
    }
    if created_at.is_empty() {
        return Err(CommandError::Input("created-at must not be empty".into()));
    }
    let graph_json = fs::read_to_string(input).map_err(|error| {
        CommandError::Input(format!("could not read {}: {error}", input.display()))
    })?;
    let graph: ConstraintGraph = serde_json::from_str(&graph_json)
        .map_err(|error| CommandError::Input(format!("invalid graph JSON: {error}")))?;
    let started = Instant::now();
    let mut diagnostic = analyze_graph(
        &graph,
        &AnalysisOptions {
            run_id: run_id.into(),
            created_at: created_at.into(),
            ..AnalysisOptions::default()
        },
    )
    .map_err(|error| CommandError::Input(error.to_string()))?;
    diagnostic.summary.scan_ms = started.elapsed().as_secs_f64() * 1_000.0;
    let status = diagnostic.summary.status.clone();
    let mut payload = serde_json::to_string(&diagnostic)
        .map_err(|error| CommandError::Internal(format!("could not encode diagnostic: {error}")))?;
    payload.push('\n');
    write_output(output, &payload)?;
    match status.as_str() {
        "pass" => Ok(EXIT_PASS),
        "warn" => Ok(EXIT_WARNING),
        "fail" => Ok(EXIT_FAILURE),
        other => Err(CommandError::Internal(format!(
            "core returned unsupported status {other:?}"
        ))),
    }
}

fn analyze_openmm_input_command(
    input: &Path,
    output: Option<&Path>,
    run_id: &str,
    created_at: &str,
) -> Result<u8, CommandError> {
    if run_id.is_empty() || created_at.is_empty() {
        return Err(CommandError::Input(
            "run id and created-at must not be empty".into(),
        ));
    }
    let input_json = fs::read_to_string(input).map_err(|error| {
        CommandError::Input(format!("could not read {}: {error}", input.display()))
    })?;
    let input: OpenMmAnalysisInput = serde_json::from_str(&input_json)
        .map_err(|error| CommandError::Input(format!("invalid OpenMM analysis input: {error}")))?;
    if input.schema_version != "constraintguard-openmm-analysis-input-v0" {
        return Err(CommandError::Input(format!(
            "unsupported OpenMM analysis input schema_version: {}",
            input.schema_version
        )));
    }
    let started = Instant::now();
    let mut diagnostic = analyze_graph_with_openmm_context(
        &input.graph,
        &input.analysis_context,
        &AnalysisOptions {
            run_id: run_id.into(),
            created_at: created_at.into(),
            ..AnalysisOptions::default()
        },
    )
    .map_err(|error| CommandError::Input(error.to_string()))?;
    diagnostic.summary.scan_ms = started.elapsed().as_secs_f64() * 1_000.0;
    let status = diagnostic.summary.status.clone();
    let mut payload = serde_json::to_string(&diagnostic)
        .map_err(|error| CommandError::Internal(format!("could not encode diagnostic: {error}")))?;
    payload.push('\n');
    write_output(output, &payload)?;
    match status.as_str() {
        "pass" => Ok(EXIT_PASS),
        "warn" => Ok(EXIT_WARNING),
        "fail" => Ok(EXIT_FAILURE),
        other => Err(CommandError::Internal(format!(
            "core returned unsupported status {other:?}"
        ))),
    }
}

fn run(command: Command) -> Result<u8, CommandError> {
    match command {
        Command::AnalyzeGraph {
            input,
            output,
            run_id,
            created_at,
        } => analyze_graph_command(
            &input,
            output.as_deref(),
            run_id.as_str(),
            created_at.as_str(),
        ),
        Command::AnalyzeOpenMmInput {
            input,
            output,
            run_id,
            created_at,
        } => analyze_openmm_input_command(
            &input,
            output.as_deref(),
            run_id.as_str(),
            created_at.as_str(),
        ),
        Command::PrintDemo => {
            validate_result(DEMO_RESULT)
                .map_err(|error| CommandError::Internal(error.to_string()))?;
            print!("{DEMO_RESULT}");
            Ok(EXIT_PASS)
        }
        Command::ValidateResult { document } => {
            let contents = fs::read_to_string(&document)
                .with_context(|| format!("failed to read {}", document.display()))
                .map_err(|error| CommandError::Input(error.to_string()))?;
            validate_result(&contents).map_err(|error| CommandError::Input(error.to_string()))?;
            println!("{}", document.display());
            Ok(EXIT_PASS)
        }
    }
}

fn main() -> ExitCode {
    let cli = match Cli::try_parse() {
        Ok(cli) => cli,
        Err(error) => {
            let display_only = matches!(
                error.kind(),
                ErrorKind::DisplayHelp | ErrorKind::DisplayVersion
            );
            let _ = error.print();
            return ExitCode::from(if display_only { EXIT_PASS } else { EXIT_INPUT });
        }
    };
    match run(cli.command) {
        Ok(code) => ExitCode::from(code),
        Err(CommandError::Input(error)) => {
            eprintln!("input error: {error}");
            ExitCode::from(EXIT_INPUT)
        }
        Err(CommandError::Internal(error)) => {
            eprintln!("internal error: {error}");
            ExitCode::from(EXIT_INTERNAL)
        }
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::Path};

    use super::{
        DEMO_RESULT, EXIT_FAILURE, EXIT_PASS, EXIT_WARNING, analyze_graph_command, validate_result,
    };
    use serde_json::Value;

    #[test]
    fn demo_has_supported_contract_envelope() {
        validate_result(DEMO_RESULT).unwrap();
    }

    #[test]
    fn unknown_contract_is_rejected() {
        let error = validate_result(r#"{"schema_version":"future"}"#).unwrap_err();
        assert!(error.to_string().contains("unsupported"));
    }

    #[test]
    fn native_analysis_returns_scientific_exit_codes_and_writes_diagnostics() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let cases = [
            (
                "fixtures/demo/chemist/valid-lammps.graph.json",
                EXIT_PASS,
                "pass",
                0,
            ),
            (
                "fixtures/demo/chemist/degenerate-openmm.graph.json",
                EXIT_WARNING,
                "warn",
                1,
            ),
            (
                "fixtures/demo/chemist/impossible-openmm.graph.json",
                EXIT_FAILURE,
                "fail",
                1,
            ),
        ];
        for (relative, expected_exit, expected_status, expected_triangles) in cases {
            let temporary = tempfile::NamedTempFile::new().unwrap();
            let exit = analyze_graph_command(
                &root.join(relative),
                Some(temporary.path()),
                "native-test",
                "2026-07-28T00:00:00Z",
            )
            .unwrap();
            let diagnostic: Value =
                serde_json::from_slice(&fs::read(temporary.path()).unwrap()).unwrap();
            assert_eq!(exit, expected_exit);
            assert_eq!(diagnostic["summary"]["status"], expected_status);
            assert!(diagnostic["summary"]["scan_ms"].as_f64().unwrap() >= 0.0);
            assert_eq!(
                diagnostic["summary"]["coverage"]["exact_complete_triangles_examined"],
                expected_triangles
            );
        }
    }
}
