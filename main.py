"""Expitope3 file-queue worker and prediction pipelines."""

import pandas
from job_status import track_job

import numpy as np

import os

# Must be set before MHCflurry imports TensorFlow.
os.environ.setdefault("TF_USE_LEGACY_KERAS", "1")

import epitope

import sequence_search

import expression_processing

import mhc_prediction

import tap_scores as tab

import cleavage_prediction

import expression_scores

import output_files

import embedding

import mlp_predict

from multiprocessing import SimpleQueue

from multiprocessing.pool import Pool

import time

from mhcflurry import class1_presentation_predictor as mhc

def worker_limit():
    """Maximum child processes per job. Set EXPITOPE_WORKERS to override."""
    try:
        count = int(os.environ.get("EXPITOPE_WORKERS", "8"))
    except ValueError:
        raise ValueError("EXPITOPE_WORKERS must be a positive integer") from None
    if count < 1:
        raise ValueError("EXPITOPE_WORKERS must be a positive integer")
    return min(count, os.cpu_count() or 1)

def split_database(proteins):
    """Split entries evenly across available workers, retaining global offsets."""
    if not len(proteins):
        raise ValueError("The sequence database is empty")
    count = min(worker_limit(), len(proteins))
    parts = np.array_split(np.asarray(proteins, dtype="object"), count)
    offsets = np.cumsum([0] + [len(part) for part in parts[:-1]]).tolist()
    return parts, offsets

def init_worker(shared_queue):
    global queue
    queue = shared_queue

def task_process(identifier):
    global queue, fix, epi, k, output_dir, proteins_split, pep_model, HLA_allel, predictor, search_index, indel_bool
    alpha = 0.2
    es = sequence_search.search_for_potential_Epitopes_new_loaded_multicore_indel(epi, k, output_dir, fix, proteins_split[identifier], search_index[identifier],indel_bool)

    queue.put(es)

def list_full_paths(directory):
    return [os.path.join(directory, file) for file in os.listdir(directory)]

def get_fixed_pos(epi):
    fix=[]
    if epi.isupper():
        return epi, fix
    elif epi.islower():
        return epi.upper(), fix
    else:
        fix = [idx + 1 for idx in range(len(epi)) if epi[idx].isupper()]
        return epi.upper(), fix

def run_mut_loaded(epi, fullseq, id, output_dir, HLA_allele, pep_model, predictor, model, tokenizer, mlp_model):
    alpha = 0.2
    thresh_pcleav=0.5
    pcleav_predictor="normal"

    epitopes = sequence_search.search_in_mut(epi, fullseq)
    cleavage_prediction.run_pepsickle_adhoc_modelnumber(epitopes, thresh_pcleav, pep_model)  ## TODO mit Args verknüpfen

    mhc_prediction.predict_new_loaded(epitopes, HLA_allele,predictor)
    tab.calculate(epitopes, alpha)  # calculates and sets tap_score for epitopes

    epitope.calculate_q_score_new(epitopes)
    f_string = ""
    hla_string = '_' + HLA_allele[0].replace('*', '_').replace(':', '_').split('-')[1]

    expression_processing.write_scores_mut(epitopes, output_dir, epi,hla_string)

    print("doing some casual embedding")
    embedding.do_embedding_loaded(epitopes, model, tokenizer)

    mlp_predict.mlp_prediction_multi_in_one_loaded_bench_create_trainingset(epitopes, output_dir, epi, f_string, hla_string, mlp_model)

def run_waiting_loaded_multicore(job_path=None, once=False):
    global fix, epi, k, output_dir, pep_model, HLA_allel, predictor, indel_bool

    from Bio import SwissProt
    from Bio import SeqIO
    indel_bool = False

    pepsickle_filese = ['database/pepsickle_default.tsv', 'database/pepsickle_gbm_C.tsv',
                        'database/pepsickle_gbm_I.tsv', 'database/pepsickle_nn_C.tsv',
                        'database/pepsickle_nn_I.tsv', ]
    # Temporary compatibility mode until matching variant tables are supplied.
    default_only = os.environ.get("EXPITOPE_PEPSICKLE_DEFAULT_ONLY", "1") == "1"
    for index in range(1, 5):
        if default_only or not os.path.isfile(pepsickle_filese[index]) or os.path.getsize(pepsickle_filese[index]) == 0:
            print(f"Pepsickle model {index + 1} uses default cleavage table (temporary fallback)")
            pepsickle_filese[index] = pepsickle_filese[0]
    loaded_pepsickle = {}
    def get_pepsickle(index):
        path = pepsickle_filese[index]
        if path not in loaded_pepsickle:
            table = pandas.read_table(path)
            if int(table["protein_id"].max()) != len(proteins):
                raise ValueError(f"{path}: protein IDs do not match the current FASTA ({len(proteins)} proteins). Supply matching cleavage tables before database-wide jobs.")
            loaded_pepsickle[path] = table
        return loaded_pepsickle[path]

    from mhcflurry import class1_presentation_predictor as mhc
    if os.environ.get("EXPITOPE_EMBEDDING_PYTHON"):
        import tensorflow as tf
        tf.config.set_visible_devices([], "GPU")
    predictor = mhc.Class1PresentationPredictor.load()

    import torch
    device = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
    if device.type != 'cpu':
        torch.cuda.set_per_process_memory_fraction(0.45, 0)

    print("Using {}".format(device))
    print("we are in the function run_waiting_loaded_multicore")
    model, tokenizer = embedding.get_T5_model()
    proteinDB="database/Expitope3_seq_database.fasta"
    proteins = list(SeqIO.parse(open(proteinDB),'fasta'))

    # These checkpoints were trained on a GPU host, so the tensors inside them
    # carry a CUDA location. Without map_location torch refuses to read them on
    # a machine without a GPU, which is what the web server is.
    checkpoints = ("./checkpoints/classifier_default.ckpt",
                   "./checkpoints/classifier_atlas.ckpt",
                   "./checkpoints/classifier_default.ckpt")
    mlp_models_loaded = [mlp_predict.MLP.load_from_checkpoint(path, weights_only=True,
                                                              map_location=device)
                         for path in checkpoints]
    mlp_models_loaded[0].eval()

    mlp_models_loaded[1].eval()
    print("loaded second model")

    mlp_models_loaded[2].eval()
    print("loaded all models")

    id = "test"
    import time
    file_path = "running"
    os.makedirs(file_path, exist_ok=True)
    os.makedirs("recent_finish", exist_ok=True)
    print("Waiting for jobs")
    while True:
        while len(list_full_paths(file_path)) == 0:
            time.sleep(1)
        else:
            job_todo = job_path or min(list_full_paths(file_path), key=lambda path: (os.path.getmtime(path), path))
            with track_job(job_todo, raise_errors=once) as job:
                if (len(job) == 7):
                    epi, hla, mismatches, outdir, pep_modle, mlp_num, kmer = job
                    HLA_allel = hla
                    mismatches = int(mismatches)
                    mlp_num = int(float(mlp_num))

                    pep_modle = int(float(pep_modle))
                    if default_only:
                        print(f"Requested cleavage model {pep_modle}; using default model 1 (temporary compatibility mode)")
                        pep_modle = 1
                    k = mismatches
                    pep_model = get_pepsickle(pep_modle - 1)
                    outdir = "./results/" + outdir
                    if kmer == "indel":
                        indel_bool = "indel"
                        kmer = "normal_seq"
                    elif kmer == "multigap":
                        indel_bool = "multigap"
                        kmer = "normal_seq"
                    else:
                        indel_bool = False
                    if not os.path.exists(outdir):
                        os.makedirs(outdir)
                    if kmer == "normal_seq":
                        run_new_app_v3_loaded_multicore(epi, mismatches, id, outdir, [hla], get_pepsickle(pep_modle - 1), predictor,
                                              model, tokenizer, mlp_models_loaded[mlp_num - 1], proteins)
                    else:
                        run_new_app_v3_loaded_multicore_kmer(epi, mismatches, id, outdir, [hla], get_pepsickle(pep_modle - 1), predictor,
                                              model, tokenizer, mlp_models_loaded[mlp_num - 1], proteins, int(kmer))
                    if once:
                        return

                elif (len(job) == 8):
                    indel_bool = False
                    epi, hla, mismatches, outdir, pep_modle, mlp_num, kmer, custom_seq = job # custom_seq, kmer
                    HLA_allel = hla
                    mismatches = int(mismatches)
                    mlp_num = int(float(mlp_num))

                    pep_modle = int(float(pep_modle))
                    if default_only:
                        print(f"Requested cleavage model {pep_modle}; using default model 1 (temporary compatibility mode)")
                        pep_modle = 1
                    k = mismatches
                    outdir = "./results/" + outdir

                    if kmer == "indel":
                        indel_bool = "indel"
                        kmer = "normal_seq"
                    elif kmer == "multigap":
                        indel_bool = "multigap"
                        kmer = "normal_seq"

                    custom_seq = custom_seq.upper()
                    if not os.path.exists(outdir):
                        os.makedirs(outdir)
                    if kmer == "normal_seq":
                        run_mut_loaded(epi, custom_seq, id, outdir, [hla], pep_modle, predictor, model, tokenizer,
                                       mlp_models_loaded[mlp_num - 1])
                    else:
                        for seq in mhc_prediction.get_all_kmers(epi, int(kmer)):
                            print(seq)
                            run_mut_loaded(seq, custom_seq, id, outdir, [hla], pep_modle, predictor, model, tokenizer,
                                           mlp_models_loaded[mlp_num - 1])
                    if once:
                        return
                else:
                    raise ValueError(f"Expected 7 or 8 job fields in {job_todo}; found {len(job)}")

def run_new_app_v3_loaded_multicore(epi_x, k_x, id, output_dir_x, HLA_allele, pep_model_x, predictor_x, model, tokenizer, mlp_model, proteins):

    global queue, fix, epi, k, output_dir, proteins_split, pep_model, HLA_allel, predictor
    global search_index
    global indel_bool


    epi = epi_x
    k = k_x
    output_dir = output_dir_x
    pep_model = pep_model_x
    predictor = predictor_x

    expression_databases = "expression_databases/pipeline"

    threshQ = 0.02
    alpha = 0.2
    thresh_pcleav = 0
    pcleav_predictor = "normal"
    epi, fix = get_fixed_pos(epi)

    proteins_split, search_index = split_database(proteins)
    number_of_task = len(proteins_split)
    print("Starting " + str(number_of_task) + " tasks")
    epitopes = set()
    shared_queue = SimpleQueue()
    print("Indel is " + str(indel_bool))
    print("starting with pool")

    with Pool(processes=number_of_task, initializer=init_worker, initargs=(shared_queue,)) as pool:
        _ = pool.map_async(task_process, range(number_of_task))
        for _ in range(number_of_task):
            epitopes.update(shared_queue.get())

    print(len(epitopes))

    if (len(epitopes) == 0):
        print(f"[SKIP] Keine Epitope gefunden für {epi} (HLA: ...). Überspringe Eintrag...")
        return

    cleavage_prediction.run_pepsickle_new_loaded2(epitopes, pep_model, thresh_pcleav=0.5)

    mhc_prediction.predict_new_loaded_once2(epitopes, HLA_allele, predictor)

    tab.calculate(epitopes, alpha)  # calculates and sets tap_score for epitopes

    epitope.calculate_q_score_new2(epitopes)
    f_string = ""
    for f in fix:
        f_string = f_string + "_" + str(f)
    if indel_bool:
        f_string = f_string + "_INDEL"
    hla_string = '_' + HLA_allele[0].replace('*', '_').replace(':', '_').split('-')[1]

    print("doing some casual embedding")
    embedding.do_embedding_loaded_once(epitopes, model, tokenizer)

    mlp_predict.mlp_prediction_reloaded(epitopes, output_dir, epi, f_string, hla_string, mlp_model)

    expression_data = expression_processing.search_expression_databases_new_v5_collapsed(epitopes, expression_databases, output_dir, epi, f_string, hla_string)

    print("expression fertig")

    log_sums, tissue_sums = expression_scores.calculate_log_sums_and_icr_v2(expression_data, threshQ, k, output_dir)
    output_files.write_Expression_to_file(expression_data, epi=epi + f_string, id2=id, output_dir=output_dir)  ### added + f_string here to print the positions of fixed amino acids. Quick and dirty
    output_files.write_LogSums_to_file(log_sums, epi + f_string, id, output_dir)
    output_files.write_TissueSums_to_file(tissue_sums, epi + f_string, id, output_dir)
    print("Wrote tables")

def task_process_kmer(identifier):
    global queue, fix_k, epi_k, k, output_dir, proteins_split, pep_model, HLA_allel, predictor, search_index, indel_bool#, thread_unifier
    es = sequence_search.search_for_potential_Epitopes_new_loaded_multicore_indel(epi_k, k, output_dir, fix_k, proteins_split[identifier], search_index[identifier],indel_bool)
    queue.put(es)

def run_new_app_v3_loaded_multicore_kmer(epi_x, k_x, id, output_dir_x, HLA_allele, pep_model_x, predictor_x, model, tokenizer, mlp_model, proteins, kmer):
    global queue, fix, epi, k, output_dir, proteins_split, pep_model, HLA_allel, predictor
    global search_index
    global epi_k, fix_k
    global thread_unifier

    epi = epi_x
    k = k_x
    output_dir = output_dir_x
    pep_model = pep_model_x
    predictor = predictor_x

    expression_databases = "expression_databases/pipeline"

    threshQ = 0.02
    alpha = 0.2
    thresh_pcleav = 0
    pcleav_predictor = "normal"
    epi, fix = get_fixed_pos(epi)

    proteins_split, search_index = split_database(proteins)
    number_of_task = len(proteins_split)
    thread_unifier = []

    print("Starting " + str(number_of_task) + " tasks")
    print(search_index)
    epitopes = set()
    shared_queue = SimpleQueue()
    print("starting with pool")

    max_retries = 5
    print("starting loop with chat")

    from multiprocessing import Queue
    shared_queue = Queue()

    for seq in mhc_prediction.get_all_kmers(epi, int(kmer)):
        epi_k, fix_k = get_fixed_pos(seq)
        with Pool(processes=number_of_task, initializer=init_worker, initargs=(shared_queue,)) as pool:
            success = False

            for attempt in range(max_retries):
                result = pool.map_async(task_process_kmer, range(number_of_task))

                result.wait()

                task_results = []
                try:
                    for _ in range(number_of_task):
                        task_results.append(shared_queue.get(timeout=100))  # Timeout to avoid indefinite waiting

                    success = True
                    break
                except Exception as e:
                    print(f"Attempt {attempt + 1}/{max_retries} failed: {e}", flush=True)
                    time.sleep(10) # bei Problemen zu 10 wechseln

                    while not shared_queue.empty():
                        shared_queue.get()

            if success:
                for result in task_results:
                    for r in result:
                        epitopes.add(r)
            else:
                print("Failed to process sequence after maximum retries.", flush=True)
                exit(0)

            print(f"Current number of epitopes: {len(epitopes)}")
            pool.close()  # Prevent new tasks
            pool.join()   # Wait for all worker processes to finish
            pool.terminate()

    print(f"Final number of epitopes: {len(epitopes)}")

    cleavage_prediction.run_pepsickle_new_loaded(epitopes, pep_model, thresh_pcleav=0.5)

    mhc_prediction.predict_new_loaded_once(epitopes, HLA_allele, predictor)

    tab.calculate(epitopes, alpha)  # calculates and sets tap_score for epitopes

    epitope.calculate_q_score_new(epitopes)
    f_string = ""
    for f in fix:
        f_string = f_string + "_" + str(f)
    hla_string = '_' + HLA_allele[0].replace('*', '_').replace(':', '_').split('-')[1]

    print("doing some casual embedding")
    epi = epi + str(kmer)
    embedding.do_embedding_loaded_once(epitopes, model, tokenizer)
    mlp_predict.mlp_prediction_loaded(epitopes, output_dir, epi, f_string, hla_string, mlp_model)

    expression_data = expression_processing.search_expression_databases_new_v4_collapsed(epitopes, expression_databases,
                                                                                  output_dir, epi, f_string, hla_string)
    print("expression fertig")

    log_sums, tissue_sums = expression_scores.calculate_log_sums_and_icr_v2(expression_data, threshQ, k,
                                                                                      output_dir)
    output_files.write_Expression_to_file(expression_data, epi=epi + f_string, id2=id,
                                         output_dir=output_dir)  ### added + f_string here to print the positions of fixed amino acids. Quick and dirty
    output_files.write_LogSums_to_file(log_sums, epi + f_string, id, output_dir)
    output_files.write_TissueSums_to_file(tissue_sums, epi + f_string, id, output_dir)
    print("Wrote tables")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", help="Process only this existing file inside running/ and exit")
    parser.add_argument("--once", action="store_true", help="Exit after one completed job")
    args = parser.parse_args()
    if args.job:
        if os.path.dirname(os.path.realpath(args.job)) != os.path.realpath("running") or not os.path.isfile(args.job):
            parser.error("--job must name an existing file directly inside running/")
    run_waiting_loaded_multicore(args.job, args.once or bool(args.job))
