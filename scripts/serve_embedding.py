"""Private stdin/stdout protocol for the separately installed GPU encoder."""
import contextlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    # Keep model diagnostics off the JSON protocol stream.
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import embedding
            if embedding.device.type != 'cuda':
                raise RuntimeError('CUDA is not available in the embedding environment')
            model, tokenizer = embedding.get_T5_model()
        print(json.dumps({'ready': 'cuda'}), flush=True)
        for line in sys.stdin:
            try:
                request = json.loads(line)
                sequence = request['sequence']
                if not isinstance(sequence, str) or not sequence:
                    raise ValueError('A nonempty protein sequence is required')
                with contextlib.redirect_stdout(sys.stderr):
                    result = embedding.get_embeddings_local(model, tokenizer, sequence, False, True, False)
                response = {'embedding': result['protein_embs']['id'].tolist()}
            except Exception as error:
                response = {'error': str(error)}
            print(json.dumps(response, allow_nan=False), flush=True)
    except Exception as error:
        print(json.dumps({'error': str(error)}), flush=True)
        raise


if __name__ == '__main__':
    main()
