use std::{env, fs, process::ExitCode};

use constraintguard_core::{AnalysisOptions, analyze_json};

fn main() -> ExitCode {
    let Some(path) = env::args().nth(1) else {
        eprintln!("usage: analyze <constraint-graph.json>");
        return ExitCode::FAILURE;
    };
    let result = fs::read_to_string(path)
        .map_err(|error| error.to_string())
        .and_then(|input| {
            analyze_json(
                &input,
                &AnalysisOptions {
                    run_id: "parity".into(),
                    created_at: "2026-07-28T00:00:00Z".into(),
                    ..AnalysisOptions::default()
                },
            )
            .map_err(|error| error.to_string())
        });
    match result {
        Ok(output) => {
            println!("{output}");
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}
