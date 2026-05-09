import asyncio
import argparse
from src.pipeline import Pipeline

def main():
    parser = argparse.ArgumentParser(description="Parametric CSG Vector Agent")
    parser.add_argument("prompt", type=str, help="The prompt to generate vector graphics for")
    parser.add_argument("--cycles", type=int, default=10, help="Maximum number of cycles")
    parser.add_argument("--output", type=str, default="output", help="Output directory")
    
    args = parser.parse_args()
    
    pipeline = Pipeline(output_root=args.output)
    asyncio.run(pipeline.run(args.prompt, max_cycles=args.cycles))

if __name__ == "__main__":
    main()
