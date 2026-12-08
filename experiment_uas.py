import csv
import random
import statistics
import time
from scheduler_logic import AdvancedCourseScheduler


def load_courses_from_csv(filepath):
    courses = []
    with open(filepath, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            courses.append({
                "id": str(row["id"]).strip(),
                "nama": str(row["nama"]).strip(),
                "sks": int(row["sks"]),
                "dosen": str(row["dosen"]).strip(),
                "rombel": str(row["rombel"]).strip(),
                "kuota": int(row["kuota"]),
            })
    return courses


class BasicUTSScheduler:
    """
    Implementasi AG Versi UTS (Pembanding):
    - Tanpa repair operator
    - Mutasi acak statis (bukan adaptif)
    - Evaluasi hanya kendala keras (1 / (1 + hard_penalties)), lalu dievaluasi ulang
      dengan metrik UAS agar perbandingan head-to-head adil.
    """

    def __init__(
        self,
        courses,
        rooms,
        slots,
        pop_size=50,
        max_gen=100,
        cx_prob=0.8,
        mut_prob=0.1,
        selection_method="Tournament",
        crossover_method="Single-Point",
    ):
        self.courses = courses
        self.rooms = rooms
        self.slots = slots
        self.pop_size = pop_size
        self.max_gen = max_gen
        self.cx_prob = cx_prob
        self.mut_prob = mut_prob
        self.selection_method = selection_method
        self.crossover_method = crossover_method

    def create_individual(self):
        return [
            {"slot": random.choice(self.slots), "room": random.choice(self.rooms)["nama"]}
            for _ in self.courses
        ]

    def calculate_fitness_uts(self, individual):
        penalties = 0
        room_cap = {r["nama"]: r.get("kapasitas", 0) for r in self.rooms}
        for i in range(len(individual)):
            c1, g1 = self.courses[i], individual[i]
            if room_cap.get(g1["room"], 0) < c1.get("kuota", 0):
                penalties += 1
            for j in range(i + 1, len(individual)):
                c2, g2 = self.courses[j], individual[j]
                if g1["slot"] == g2["slot"]:
                    if g1["room"] == g2["room"]:
                        penalties += 1
                    if c1.get("dosen") == c2.get("dosen"):
                        penalties += 1
                    if c1.get("rombel") == c2.get("rombel"):
                        penalties += 1
        return 1.0 / (1.0 + penalties)

    def selection(self, population, fitnesses):
        if self.selection_method == "Roulette Wheel":
            total_fit = sum(fitnesses)
            probs = [f / total_fit for f in fitnesses] if total_fit > 0 else [1.0 / len(population)] * len(population)
            return [[g.copy() for g in ind] for ind in random.choices(population, weights=probs, k=len(population))]
        k_size = min(3, len(population))
        selected = []
        for _ in range(len(population)):
            idx = max(random.sample(range(len(population)), k_size), key=lambda i: fitnesses[i])
            selected.append([g.copy() for g in population[idx]])
        return selected

    def crossover(self, p1, p2):
        if random.random() < self.cx_prob and len(p1) > 2:
            if self.crossover_method == "Uniform":
                c1, c2 = [], []
                for g1, g2 in zip(p1, p2):
                    if random.random() < 0.5:
                        c1.append(g1.copy())
                        c2.append(g2.copy())
                    else:
                        c1.append(g2.copy())
                        c2.append(g1.copy())
                return c1, c2
            pt = random.randint(1, len(p1) - 1)
            return (
                [g.copy() for g in p1[:pt]] + [g.copy() for g in p2[pt:]],
                [g.copy() for g in p2[:pt]] + [g.copy() for g in p1[pt:]],
            )
        return [g.copy() for g in p1], [g.copy() for g in p2]

    def mutate(self, individual):
        for gene in individual:
            if random.random() < self.mut_prob:
                if random.random() < 0.5:
                    gene["slot"] = random.choice(self.slots)
                else:
                    gene["room"] = random.choice(self.rooms)["nama"]
        return individual

    def run(self):
        population = [self.create_individual() for _ in range(self.pop_size)]
        fitnesses = [self.calculate_fitness_uts(ind) for ind in population]
        best_idx = max(range(len(population)), key=lambda i: fitnesses[i])
        best_ind = [g.copy() for g in population[best_idx]]
        best_fit = fitnesses[best_idx]

        for _ in range(1, self.max_gen + 1):
            if best_fit >= 1.0:
                break
            mating_pool = self.selection(population, fitnesses)
            next_pop = [[g.copy() for g in best_ind]]
            idx = 0
            while len(next_pop) < self.pop_size:
                c1, c2 = self.crossover(mating_pool[idx % len(mating_pool)], mating_pool[(idx + 1) % len(mating_pool)])
                idx += 2
                next_pop.append(self.mutate(c1))
                if len(next_pop) < self.pop_size:
                    next_pop.append(self.mutate(c2))
            population = next_pop
            fitnesses = [self.calculate_fitness_uts(ind) for ind in population]
            gen_best = max(range(len(population)), key=lambda i: fitnesses[i])
            if fitnesses[gen_best] > best_fit:
                best_fit = fitnesses[gen_best]
                best_ind = [g.copy() for g in population[gen_best]]

        return best_ind, best_fit


def run_parameter_tuning(courses, rooms, slots, runs_per_config=5):
    print("=== 1. EKSPERIMEN PENYETELAN PARAMETER (PARAMETER TUNING) ===")
    tuning_configs = [
        # Variasi Ukuran Populasi
        {"label": "Pop=50, Pc=0.8, Pm=0.05, Tournament", "pop": 50, "pc": 0.8, "pm": 0.05, "sel": "Tournament"},
        {"label": "Pop=100, Pc=0.8, Pm=0.05, Tournament", "pop": 100, "pc": 0.8, "pm": 0.05, "sel": "Tournament"},
        {"label": "Pop=200, Pc=0.8, Pm=0.05, Tournament", "pop": 200, "pc": 0.8, "pm": 0.05, "sel": "Tournament"},
        # Variasi Probabilitas Crossover
        {"label": "Pop=100, Pc=0.6, Pm=0.05, Tournament", "pop": 100, "pc": 0.6, "pm": 0.05, "sel": "Tournament"},
        {"label": "Pop=100, Pc=0.9, Pm=0.05, Tournament", "pop": 100, "pc": 0.9, "pm": 0.05, "sel": "Tournament"},
        # Variasi Probabilitas Mutasi
        {"label": "Pop=100, Pc=0.8, Pm=0.01, Tournament", "pop": 100, "pc": 0.8, "pm": 0.01, "sel": "Tournament"},
        {"label": "Pop=100, Pc=0.8, Pm=0.10, Tournament", "pop": 100, "pc": 0.8, "pm": 0.10, "sel": "Tournament"},
        # Variasi Metode Seleksi
        {"label": "Pop=100, Pc=0.8, Pm=0.05, Roulette Wheel", "pop": 100, "pc": 0.8, "pm": 0.05, "sel": "Roulette Wheel"},
    ]

    results = []
    for cfg in tuning_configs:
        fits, times = [], []
        for r in range(runs_per_config):
            random.seed(100 + r)
            t0 = time.perf_counter()
            sched = AdvancedCourseScheduler(
                courses=courses,
                rooms=rooms,
                slots=slots,
                pop_size=cfg["pop"],
                max_gen=150,
                cx_prob=cfg["pc"],
                mut_prob=cfg["pm"],
                selection_method=cfg["sel"],
                crossover_method="Single-Point",
            )
            _, best_fit, _, _, _, _, _ = sched.run()
            elapsed = time.perf_counter() - t0
            fits.append(best_fit)
            times.append(elapsed)

        row = {
            "Konfigurasi": cfg["label"],
            "Mean_Fitness": round(statistics.mean(fits), 6),
            "SD_Fitness": round(statistics.stdev(fits), 6) if len(fits) > 1 else 0.0,
            "Mean_Time_Sec": round(statistics.mean(times), 4),
            "_cfg": cfg,
        }
        results.append(row)
        print(
            f"{row['Konfigurasi']:<42} | Mean Fit: {row['Mean_Fitness']:.6f} | "
            f"SD: {row['SD_Fitness']:.6f} | Time: {row['Mean_Time_Sec']:.4f}s"
        )

    with open("hasil_tuning_uas.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Konfigurasi", "Mean_Fitness", "SD_Fitness", "Mean_Time_Sec"])
        writer.writeheader()
        for r in results:
            writer.writerow({k: r[k] for k in ["Konfigurasi", "Mean_Fitness", "SD_Fitness", "Mean_Time_Sec"]})

    best_cfg = max(results, key=lambda x: x["Mean_Fitness"])["_cfg"]
    print(f"\n>> Konfigurasi Terbaik Terpilih: {best_cfg['label']}\n")
    return best_cfg


def run_30_runs_comparison(courses, rooms, slots, best_cfg, num_runs=30):
    print(f"=== 2. EVALUASI {num_runs} KALI RUN: AG UAS VS AG UTS ===")
    uas_fits, uas_times, uas_valid = [], [], 0
    uts_fits, uts_times, uts_valid = [], [], 0

    evaluator = AdvancedCourseScheduler(courses=courses, rooms=rooms, slots=slots)
    detail_rows = []

    for run_idx in range(1, num_runs + 1):
        seed_val = 1000 + run_idx

        # Run AG UAS
        random.seed(seed_val)
        t0 = time.perf_counter()
        ag_uas = AdvancedCourseScheduler(
            courses=courses,
            rooms=rooms,
            slots=slots,
            pop_size=best_cfg["pop"],
            max_gen=150,
            cx_prob=best_cfg["pc"],
            mut_prob=best_cfg["pm"],
            selection_method=best_cfg["sel"],
            crossover_method="Single-Point",
        )
        (
            best_ind_uas,
            best_fit_uas,
            _,
            _,
            _,
            hard_uas,
            soft_uas,
        ) = ag_uas.run()
        time_uas = time.perf_counter() - t0
        if hard_uas == 0:
            uas_valid += 1
        uas_fits.append(best_fit_uas)
        uas_times.append(time_uas)

        # Run AG UTS (dengan seed yang sama)
        random.seed(seed_val)
        t0 = time.perf_counter()
        ag_uts = BasicUTSScheduler(
            courses=courses,
            rooms=rooms,
            slots=slots,
            pop_size=best_cfg["pop"],
            max_gen=150,
            cx_prob=best_cfg["pc"],
            mut_prob=best_cfg["pm"],
            selection_method=best_cfg["sel"],
            crossover_method="Single-Point",
        )
        best_ind_uts, _ = ag_uts.run()
        time_uts = time.perf_counter() - t0
        # Evaluasi solusi AG UTS memakai rumus fitness UAS agar sebanding
        best_fit_uts_eval, hard_uts, soft_uts = evaluator.evaluate_constraints_uas(
            best_ind_uts
        )
        if hard_uts == 0:
            uts_valid += 1
        uts_fits.append(best_fit_uts_eval)
        uts_times.append(time_uts)

        detail_rows.append(
            {
                "Run": run_idx,
                "Seed": seed_val,
                "UAS_Fitness": round(best_fit_uas, 6),
                "UAS_Hard_Violations": hard_uas,
                "UAS_Soft_Penalties": round(soft_uas, 2),
                "UAS_Time_Sec": round(time_uas, 4),
                "UTS_Fitness_Eval": round(best_fit_uts_eval, 6),
                "UTS_Hard_Violations": hard_uts,
                "UTS_Soft_Penalties": round(soft_uts, 2),
                "UTS_Time_Sec": round(time_uts, 4),
            }
        )

    with open("hasil_30_run_uas_vs_uts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(detail_rows[0].keys()))
        writer.writeheader()
        writer.writerows(detail_rows)

    print("Ringkasan Akhir (30 Run):")
    print(
        f"- AG Versi UAS | Mean Fitness: {statistics.mean(uas_fits):.6f} | "
        f"SD: {statistics.stdev(uas_fits):.6f} | Valid: {uas_valid}/{num_runs} | "
        f"Mean Time: {statistics.mean(uas_times):.4f}s"
    )
    print(
        f"- AG Versi UTS | Mean Fitness: {statistics.mean(uts_fits):.6f} | "
        f"SD: {statistics.stdev(uts_fits):.6f} | Valid: {uts_valid}/{num_runs} | "
        f"Mean Time: {statistics.mean(uts_times):.4f}s"
    )


if __name__ == "__main__":
    # Ganti path sesuai nama file jadwal eksternal kamu
    courses_data = load_courses_from_csv("jadwal.csv")

    # Sesuaikan daftar ruangan & slot waktu dengan kondisi nyata prodi/kampus
    rooms_data = [
        {"nama": "FT3", "kapasitas": 50},
        {"nama": "FT4", "kapasitas": 50},
        {"nama": "FT5", "kapasitas": 60},
        {"nama": "FT6", "kapasitas": 60},
        {"nama": "FT7", "kapasitas": 60},
        {"nama": "FT8", "kapasitas": 70},
        {"nama": "FT9", "kapasitas": 90},
        {"nama": "GKTA-LT4", "kapasitas": 60},
        {"nama": "GKTA-LT5", "kapasitas": 60},
        {"nama": "Audit", "kapasitas": 120},
    ]
    slots_data = [
        f"{d} {t}"
        for d in ["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]
        for t in ["07:00", "09:30", "12:00", "14:30", "16:30"]
    ]

    best_config = run_parameter_tuning(courses_data, rooms_data, slots_data, runs_per_config=5)
    run_30_runs_comparison(courses_data, rooms_data, slots_data, best_config, num_runs=30)