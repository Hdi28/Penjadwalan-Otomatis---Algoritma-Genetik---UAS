import random


class AdvancedCourseScheduler:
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
        hard_weight=100.0,
        soft_weight=5.0,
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
        self.hard_weight = hard_weight
        self.soft_weight = soft_weight

    def create_individual(self):
        """Membuat satu kromosom: alokasi acak (slot, ruang) dengan filter kapasitas."""
        individual = []
        for course in self.courses:
            slot = random.choice(self.slots)
            suitable_rooms = [
                r for r in self.rooms if r.get("kapasitas", 0) >= course.get("kuota", 0)
            ]
            if not suitable_rooms:
                suitable_rooms = self.rooms
            room = random.choice(suitable_rooms)
            individual.append({"slot": slot, "room": room["nama"]})
        return individual

    def evaluate_constraints_uas(self, individual):
        """
        Menghitung rincian pelanggaran kendala keras (hard_penalties),
        kendala lunak (soft_penalties), serta nilai fitness berbobot.
        """
        hard_penalties = 0
        soft_penalties = 0.0
        room_capacity_map = {r["nama"]: r.get("kapasitas", 0) for r in self.rooms}

        for i in range(len(individual)):
            c1 = self.courses[i]
            g1 = individual[i]

            # 1. Kendala Keras: Kapasitas Ruangan
            if room_capacity_map.get(g1["room"], 0) < c1.get("kuota", 0):
                hard_penalties += 1

            slot_str = str(g1.get("slot", ""))
            parts1 = slot_str.split()
            day1 = parts1[0] if parts1 else ""

            for j in range(i + 1, len(individual)):
                c2 = self.courses[j]
                g2 = individual[j]

                if g1["slot"] == g2["slot"]:
                    if g1["room"] == g2["room"]:
                        hard_penalties += 1  # Bentrok Ruang
                    if c1.get("dosen") == c2.get("dosen"):
                        hard_penalties += 1  # Bentrok Dosen
                    if c1.get("rombel") == c2.get("rombel"):
                        hard_penalties += 1  # Bentrok Rombel

                # 2. Kendala Lunak: Penumpukan jadwal pada rombel yang sama di hari yang sama
                parts2 = str(g2.get("slot", "")).split()
                day2 = parts2[0] if parts2 else ""
                if (
                    c1.get("rombel") == c2.get("rombel")
                    and day1
                    and day1 == day2
                    and g1.get("slot") != g2.get("slot")
                ):
                    soft_penalties += 0.5

            # 2. Kendala Lunak: Preferensi waktu (slot sore/malam akhir)
            if "16:30" in slot_str or "Malam" in slot_str:
                if c1.get("dosen") == "Dosen Prioritas":
                    soft_penalties += 0.5
                else:
                    soft_penalties += 0.25

        total_score = (hard_penalties * self.hard_weight) + (soft_penalties * self.soft_weight)
        fitness = 1.0 / (1.0 + total_score)
        return fitness, hard_penalties, soft_penalties

    def calculate_fitness_uas(self, individual):
        """Wrapper agar kompatibel jika hanya nilai fitness yang dibutuhkan."""
        fitness, _, _ = self.evaluate_constraints_uas(individual)
        return fitness

    def selection(self, population, fitnesses):
        """Seleksi induk menggunakan Tournament Selection atau Roulette Wheel."""
        if not population:
            return []

        if self.selection_method == "Roulette Wheel":
            total_fit = sum(fitnesses)
            if total_fit <= 0:
                probs = [1.0 / len(population)] * len(population)
            else:
                probs = [f / total_fit for f in fitnesses]
            return [
                [gene.copy() for gene in chosen]
                for chosen in random.choices(population, weights=probs, k=len(population))
            ]

        k_size = min(3, len(population))
        selected = []
        for _ in range(len(population)):
            aspirants_idx = random.sample(range(len(population)), k_size)
            best_idx = max(aspirants_idx, key=lambda idx: fitnesses[idx])
            selected.append([gene.copy() for gene in population[best_idx]])
        return selected

    def crossover(self, parent1, parent2):
        """Crossover Single-Point atau Uniform."""
        if random.random() < self.cx_prob and len(parent1) > 2:
            if self.crossover_method == "Uniform":
                child1, child2 = [], []
                for g1, g2 in zip(parent1, parent2):
                    if random.random() < 0.5:
                        child1.append(g1.copy())
                        child2.append(g2.copy())
                    else:
                        child1.append(g2.copy())
                        child2.append(g1.copy())
                return child1, child2

            point = random.randint(1, len(parent1) - 1)
            child1 = [g.copy() for g in parent1[:point]] + [g.copy() for g in parent2[point:]]
            child2 = [g.copy() for g in parent2[:point]] + [g.copy() for g in parent1[point:]]
            return child1, child2

        return [g.copy() for g in parent1], [g.copy() for g in parent2]

    def repair_operator(self, individual):
        """Repair Operator: Memperbaiki alokasi ruangan jika kapasitas kurang dari kuota."""
        room_capacity_map = {r["nama"]: r.get("kapasitas", 0) for r in self.rooms}
        for i, gene in enumerate(individual):
            course = self.courses[i]
            quota = course.get("kuota", 0)
            if room_capacity_map.get(gene["room"], 0) < quota:
                valid_rooms = [r for r in self.rooms if r.get("kapasitas", 0) >= quota]
                if valid_rooms:
                    gene["room"] = random.choice(valid_rooms)["nama"]
        return individual

    def adaptive_mutation(self, individual, current_gen):
        """Mutasi Adaptif: Probabilitas mutasi meningkat bertahap seiring generasi."""
        progress_ratio = current_gen / max(1, self.max_gen)
        effective_mut_prob = min(0.5, self.mut_prob * (1.0 + progress_ratio))

        for gene in individual:
            if random.random() < effective_mut_prob:
                if random.random() < 0.5:
                    gene["slot"] = random.choice(self.slots)
                else:
                    gene["room"] = random.choice(self.rooms)["nama"]

        return self.repair_operator(individual)

    def run(self, progress_bar=None, status_text=None):
        """Menjalankan siklus evolusi Algoritma Genetika."""
        population = [self.repair_operator(self.create_individual()) for _ in range(self.pop_size)]
        evals = [self.evaluate_constraints_uas(ind) for ind in population]
        fitnesses = [ev[0] for ev in evals]

        best_idx = max(range(len(population)), key=lambda idx: fitnesses[idx])
        best_ind = [gene.copy() for gene in population[best_idx]]
        best_fit, best_hard, best_soft = evals[best_idx]

        h_best = [best_fit]
        h_avg = [sum(fitnesses) / len(fitnesses)]
        sol_gen = 0 if best_fit >= 1.0 else None

        for gen in range(1, self.max_gen + 1):
            if best_fit >= 1.0:
                if progress_bar is not None:
                    progress_bar.progress(1.0)
                if status_text is not None:
                    status_text.text(f"Solusi optimal ditemukan pada generasi ke-{sol_gen}!")
                break

            mating_pool = self.selection(population, fitnesses)
            next_population = [[gene.copy() for gene in best_ind]]

            idx = 0
            while len(next_population) < self.pop_size:
                p1 = mating_pool[idx % len(mating_pool)]
                p2 = mating_pool[(idx + 1) % len(mating_pool)]
                idx += 2

                c1, c2 = self.crossover(p1, p2)
                c1 = self.adaptive_mutation(c1, gen)
                next_population.append(c1)

                if len(next_population) < self.pop_size:
                    c2 = self.adaptive_mutation(c2, gen)
                    next_population.append(c2)

            population = next_population
            evals = [self.evaluate_constraints_uas(ind) for ind in population]
            fitnesses = [ev[0] for ev in evals]

            gen_best_idx = max(range(len(population)), key=lambda i: fitnesses[i])
            if fitnesses[gen_best_idx] > best_fit:
                best_fit, best_hard, best_soft = evals[gen_best_idx]
                best_ind = [gene.copy() for gene in population[gen_best_idx]]
                if best_fit >= 1.0 and sol_gen is None:
                    sol_gen = gen

            h_best.append(best_fit)
            h_avg.append(sum(fitnesses) / len(fitnesses))

            if progress_bar is not None:
                progress_bar.progress(min(1.0, gen / self.max_gen))
            if status_text is not None:
                status_text.text(
                    f"Generasi {gen}/{self.max_gen} | Best Fitness: {best_fit:.4f} | "
                    f"Hard: {best_hard} | Soft: {best_soft:.2f} | Avg Fitness: {h_avg[-1]:.4f}"
                )

        if progress_bar is not None:
            progress_bar.progress(1.0)

        return best_ind, best_fit, h_best, h_avg, sol_gen, best_hard, best_soft