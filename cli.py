import asyncio
import argparse
from src.agent import Pipeline

def main():
    parser = argparse.ArgumentParser(description="Parametric Vector Agent")
    parser.add_argument("prompt", type=str, help="The prompt to generate vector graphics for")
    parser.add_argument("--cycles", type=int, default=15, help="Maximum number of cycles")
    parser.add_argument("--output", type=str, default="output", help="Output directory")
    
    args = parser.parse_args()
    
    pipeline = Pipeline(output_root=args.output)
    try:
        asyncio.run(pipeline.run(args.prompt, max_cycles=args.cycles))
    except KeyboardInterrupt:
        print("\nSession interrupted by user.")
        pipeline.lm._persist()
    except Exception as e:
        print(f"\nSession failed with exception: {e}")
        pipeline.lm._persist()
        raise

if __name__ == "__main__":
    main()
