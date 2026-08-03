use std::{env, fs, process::ExitCode, time::Instant};

use constraintguard_core::{AnalysisOptions, analyze_json};

fn main() -> ExitCode {
    let Some(path) = env::args().nth(1) else {
        eprintln!("usage: benchmark <constraint-graph.json> [iterations]");
        return ExitCode::FAILURE;
    };
    let iterations = env::args()
        .nth(2)
        .and_then(|value| value.parse::<u32>().ok())
        .unwrap_or(1_000);
    let input = match fs::read_to_string(path) {
        Ok(input) => input,
        Err(error) => {
            eprintln!("{error}");
            return ExitCode::FAILURE;
        }
    };
    let options = AnalysisOptions::default();
    let start = Instant::now();
    for _ in 0..iterations {
        if let Err(error) = analyze_json(&input, &options) {
            eprintln!("{error}");
            return ExitCode::FAILURE;
        }
    }
    println!("{:.6}", start.elapsed().as_secs_f64() * 1_000.0);
    ExitCode::SUCCESS
}
