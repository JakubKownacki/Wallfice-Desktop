"""One session state for interactive exercises, review and timed practice."""

import random
import time
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QProgressBar, QPlainTextEdit, QVBoxLayout
from .edu_style import text, button, line, panel, field, combo
from .dom_widgets import confirm
from ..office import education as ed


def pick_button(value, fn):
    w = button("", fn)
    w.setAccessibleName(value)
    lay = QVBoxLayout(w)
    lay.setContentsMargins(15, 9, 15, 9)
    desc = text(value)
    desc.setAttribute(Qt.WA_TransparentForMouseEvents)
    desc.setTextInteractionFlags(Qt.NoTextInteraction)
    lay.addWidget(desc)
    # QPushButton ignores its child layout's natural height.
    w.setMinimumHeight(57)
    return w


class Sessions:
    def begin(self, mode, scope="Na dziś", language="en", minutes=0, practice=0):
        ids = self.lib.queue(self.deck, scope)
        if not ids:
            raise ValueError(
                "Brak kart w wybranej grupie. Wybierz cały zestaw lub wróć po kolejnej powtórce."
            )
        if self.lib.session(self.deck.uid) and not confirm(
            self, "Zastąpić poprzednią rundę? Historia odpowiedzi pozostanie zapisana."
        ):
            return
        exam = mode in ed.MODES[8:]
        if exam:
            random.shuffle(ids)
        self.state = dict(
            mode=mode,
            ids=ids[:practice*2] if practice else ids,
            practice_until=time.time()+practice*60 if practice else 0,
            step=0,
            right=0,
            errors=[],
            lang=language,
            seed=random.randrange(2**30),
            end=time.time() + 60 * minutes if exam and minutes else 0,
        )
        self.lib.save_session(self.deck.uid, self.state)
        self.exercise()

    def resume(self):
        self.state = self.lib.session(self.deck.uid)
        if self.state:
            self.exercise()
        else:
            self.begin(ed.MODES[0])

    def tick_exam(self):
        if not getattr(self, "clock", None):
            return
        seconds = max(0, int((self.state.get("practice_until") or self.state["end"]) - time.time()))
        self.clock.setText(f"{seconds // 60:02d}:{seconds % 60:02d}")
        if not seconds:
            if self.state.get("practice_until"):
                self.clock.setText("Dokończ kartę")
                self.timer.stop()
            else:self.finish_round(timed=True)

    def exercise(self):
        st = self.state
        n = st["step"]
        if n and st.get("practice_until") and time.time()>=st["practice_until"]:
            st["ids"]=st["ids"][:n]
        if n >= len(st["ids"]):
            self.finish_round()
            return
        self.page("Trening")
        self.scored = False
        self.answer_value = ""
        self.tutor_info = None
        self.card_id = st["ids"][n]
        self.card = self.deck.cards[self.card_id]
        mode = st["mode"]
        self.exam = mode in ed.MODES[8:]
        self.mode = mode
        if not self.exam and st.get("feedback"):
            data = st["feedback"].copy()
            if data["group"]:
                data["group"] = [
                    (self.deck.cards[index], ok, answer) for index, ok, answer in data["group"]
                ]
            return self.respond(**data)
        if self.exam:
            pattern = (1, 3, 2, 6, 6) if mode == ed.MODES[8] else (1, 3, 1, 2, 6)
            self.mode = ed.MODES[pattern[n % len(pattern)]]
        self.rng = random.Random(st.get("seeds", {}).get(str(self.card_id), st["seed"] + n))
        self.body.addLayout(
            line(
                (text(self.deck.title, "subtitle"), 1),
                text(f"{n + 1} / {len(st['ids'])}", "sub", False),
                button("Przerwij", self.overview),
            )
        )
        progress = QProgressBar()
        progress.setRange(0, len(st["ids"]))
        progress.setValue(n)
        progress.setTextVisible(False)
        self.body.addWidget(progress)
        pane, self.work = panel(pad=23)
        self.body.addWidget(pane)
        heading = self.mode if not self.exam else mode + "   /   " + self.mode
        bar = line((text(heading.upper(), "over"), 1))
        if st.get("practice_until"):
            self.clock=text("", "subtitle", False)
            bar.addWidget(self.clock)
            self.timer.start()
        if self.exam:
            if st["end"]:
                self.clock = text("", "subtitle", False)
                bar.addWidget(self.clock)
                self.timer.start()
            bar.addWidget(button("Oddaj pracę", self.submit_exam))
        else:
            bar.addWidget(text(f"Poprawne odpowiedzi  ·  {st['right']}", "sub", False))
        self.work.addLayout(bar)
        self.work.addSpacing(6)
        c = self.card
        needs_choices = self.mode in ed.MODES[1:2] + ed.MODES[3:6]
        choices = (
            ed.options(c, self.deck.cards, self.rng, generate_numbers=self.mode not in ed.MODES[4:6])
            if needs_choices
            else []
        )
        if needs_choices and len(choices) < 2:
            self.work.addWidget(text("Za mało różnych odpowiedzi. Uzupełnij pole samodzielnie.", "sub"))
            self.mode = ed.MODES[2]
        if self.mode == ed.MODES[3]:
            self.true = self.rng.choice([True, False])
            alt = c.main if self.true else next(v for v in choices if v != c.main)
            self.work.addWidget(text("Czy to połączenie zgadza się z kluczem?", "sub"))
            self.work.addWidget(text(c.q + "   →   " + alt, "question"))
            self.work.addLayout(
                line(
                    button("Prawda", lambda: self.respond(self.true, "Prawda")),
                    button("Fałsz", lambda: self.respond(not self.true, "Fałsz")),
                    None,
                )
            )
        elif self.mode in ed.MODES[4:6]:
            self.group_task(choices)
        else:
            self.work.addWidget(text(c.q, "question"))
            if self.mode == ed.MODES[0]:
                self.work.addWidget(text("Przywołaj odpowiedź z pamięci. Potem sprawdź się.", "sub"))
                self.work.addSpacing(18)
                show = button("Pokaż odpowiedź", self.reveal, "primary")
                self.work.addLayout(line(show, button("Popraw pytanie",lambda:self.edit_cards(focus=self.card_id)), None))
                self.reveal_button = show
            elif self.mode == ed.MODES[1]:
                for i, v in enumerate(choices):
                    option = pick_button(f"{'ABCD'[i]}     {v}", lambda v=v: self.respond(v == c.main, v))
                    self.work.addWidget(option)
                    self.wrap_buttons.append(option)
            else:
                self.written()
        if not self.exam:
            self.body.addWidget(
                text("Postęp zapisuje się po każdej ocenie. Możesz przerwać i wrócić do tej rundy.", "sub")
            )
        self.body.addStretch()
        if self.clock:
            self.tick_exam()

    def group_task(self, choices):
        matching = self.mode == ed.MODES[4]
        c = self.card
        pool = [c]
        for v in choices:
            item = next(
                (x for x in self.deck.cards if x.main == v and x.q not in {a.q for a in pool}), None
            )
            if item and v != c.main:
                pool.append(item)
        if len(pool) < 2:
            self.work.addWidget(text(c.q, "question"))
            return self.written()
        self.rng.shuffle(pool)
        if matching:
            wanted = [x.main for x in pool]
            title = "Połącz pytania z odpowiedziami"
        else:
            wanted, title = ed.sequence(pool)
        self.work.addWidget(text(title, "question"))
        values = list(wanted)
        self.rng.shuffle(values)
        if values == wanted:
            values = values[1:] + values[:1]
        chosen = []
        prompt = text("", "subtitle")
        self.work.addWidget(prompt)
        current = text("", "sub")
        self.work.addWidget(current)
        options = []

        def update():
            idx = len(chosen)
            prompt.setText(
                (f"{idx + 1}. " + pool[idx].q if matching else "Wybierz kolejny element")
                if idx < len(pool)
                else "Gotowe do sprawdzenia"
            )
            current.setText("   →   ".join(chosen))
            for w, value in zip(options, values):
                w.setEnabled(value not in chosen)
            done.setEnabled(idx == len(pool))
            undo.setEnabled(bool(idx))

        def pick(value):
            if value not in chosen:
                chosen.append(value)
            update()

        def back():
            if chosen:
                chosen.pop()
            update()

        def check():
            if matching:
                outcomes = [(x, got == x.main, got) for x, got in zip(pool, chosen)]
                self.card = next((x for x, correct, _ in outcomes if not correct), c)
                self.respond(
                    all(o[1] for o in outcomes),
                    "\n".join(f"{x.q} → {v}" for x, _, v in outcomes),
                    solution="\n".join(f"{x.q} → {x.main}" for x in pool),
                    group=outcomes,
                )
            else:
                # The grade belongs to the ordering task, not knowledge of a random definition.
                self.respond(chosen == wanted, " → ".join(chosen), solution=" → ".join(wanted), order=True)

        for v in values:
            w = pick_button(v, lambda v=v: pick(v))
            self.wrap_buttons.append(w)
            self.work.addWidget(w)
            options.append(w)
        undo = button("Cofnij wybór", back)
        done = button("Sprawdź", check, "primary")
        self.work.addLayout(line(undo, None, done))
        update()

    def reveal(self):
        self.reveal_button.hide()
        self.work.addWidget(text(self.card.a, "solution"))
        self.work.addWidget(text(self.card.source, "sub"))
        self.work.addLayout(
            line(
                button("Do powtórki", lambda: self.respond(False, "Samoocena")),
                button("Umiem", lambda: self.respond(True, "Samoocena"), "primary"),
                None,
            )
        )

    def written(self):
        long = self.mode == ed.MODES[6]
        if long:
            answer = QPlainTextEdit()
            answer.setPlaceholderText("Wyjaśnij własnymi słowami…")
            answer.setFixedHeight(118)
            get = answer.toPlainText
        else:
            answer = field("", "Twoja odpowiedź", 5000)
            get = answer.text
        self.work.addWidget(answer)
        answer.setFocus()

        def check():
            value = get().strip()
            if not value:
                raise ValueError("Najpierw wpisz odpowiedź.")
            ok, why = ed.grade(value, self.card.a)
            self.respond(ok, value, why)

        action = button("Zatwierdź" if self.exam else "Sprawdź", check, "primary")
        if not long:
            answer.returnPressed.connect(action.click)
        if self.mode == ed.MODES[7]:
            from .edu_voice import record, read_voice, say

            lang = self.state["lang"]
            self.work.addWidget(
                text(
                    "Odsłuchaj wzór lub odpowiedz z pamięci. Sprawdź zapis rozpoznanej wypowiedzi przed oceną. Oceniane są słowa, nie akcent.",
                    "sub",
                )
            )
            self.work.addLayout(
                line(
                    button("Odsłuchaj wzór", lambda: say(self, self.card.main, lang)),
                    button("Mikrofon", lambda: record(self, lang, answer)),
                    button("Z pliku", lambda: read_voice(self, lang, answer)),
                    None,
                )
            )

        def assess():
            value = get().strip()
            if not value:
                raise ValueError("Najpierw wpisz odpowiedź.")
            card = self.card

            def done(result):
                feedback = (
                    "Ocena AI · porównaj ją z kluczem.\n"
                    + result["steps"]
                    + "\n\nĆwiczenie · "
                    + result["exercise"]
                )
                self.respond(result["correct"], value, feedback)

            self.ai(
                "Ocena odpowiedzi",
                lambda engine, cancel, p: ed.tutor(engine, card, value, "Oceń sens wypowiedzi."),
                done,
            )

        controls = line(action, button("Nie wiem", lambda: self.respond(False, "")), None)
        if long and not self.exam:
            controls.insertWidget(1, button("Oceń z AI", assess))
        self.work.addLayout(controls)

    def respond(self, good, value, why="", solution="", group=None, order=False):
        if self.scored:
            return
        self.scored = True
        self.answer_value = value
        self.solution = solution or self.card.a
        self.group_result = group
        self.order_task = order
        self.initial_good = good
        if self.exam:
            self.commit_answer(good)
            return self.exercise()
        # Save the feedback screen until the learner has confirmed or overridden the result.
        if "feedback" not in self.state:
            rows = None
            if group:
                indices = {c.key: i for i, c in enumerate(self.deck.cards)}
                rows = [(indices[c.key], ok, answer) for c, ok, answer in group]
            self.state["feedback"] = dict(
                good=good, value=value, why=why, solution=solution, group=rows, order=order
            )
            self.lib.save_session(self.deck.uid, self.state)
        self.page("Trening")
        status, box = panel("mint" if good else "rose", 19)
        self.body.addWidget(status)
        box.addWidget(text("Dobra odpowiedź" if good else "Wróćmy do tego", "title"))
        if why:
            box.addWidget(text(why, "sub"))
        if not group and not order:
            box.addWidget(text(self.card.q, "subtitle"))
        if value and value != "Samoocena":
            box.addWidget(text("Twoja odpowiedź  ·  " + value))
        box.addWidget(text("Klucz  ·  " + self.solution, "solution"))
        self.body.addLayout(
            line(
                button("Dalej", lambda: self.next_answer(good), "primary"),
                *(
                    [
                        button(
                            "Zalicz po porównaniu" if not good else "Powtórzę",
                            lambda: self.next_answer(not good),
                        )
                    ]
                    if not group and not order
                    else []
                ),
                None,
            )
        )
        if not group and not order:
            w, b = panel()
            b.addWidget(text(f"ŹRÓDŁO   /   FRAGMENT {self.card.number}", "over"))
            b.addWidget(text(self.card.source))
            if self.card.explanation:
                b.addWidget(text(self.card.explanation))
            self.body.addWidget(w)
            self.tutor_box(self.card, value)
        self.body.addStretch()

    def commit_answer(self, correct):
        st = self.state
        st.pop("feedback", None)
        st["right"] += int(correct)
        rows = self.group_result or [(self.card, correct, self.answer_value)]
        by_key = (
            {c.key: i for i, c in enumerate(self.deck.cards)}
            if self.group_result
            else {self.card.key: self.card_id}
        )
        for card, ok, answer in rows:
            if self.order_task:
                self.lib.order_score(self.deck.uid, card, ok, st["mode"])
            else:
                self.lib.score(self.deck.uid, card, ok, st["mode"])
            if not ok:
                st["errors"].append(
                    [by_key[card.key], answer[:1500], self.solution if self.order_task else ""]
                )
        st["step"] += 1
        self.lib.save_session(self.deck.uid, st)

    def next_answer(self, correct):
        self.commit_answer(correct)
        self.exercise()

    def submit_exam(self):
        if confirm(self, "Oddać pracę teraz? Puste odpowiedzi będą liczone jako błędy."):
            self.finish_round(timed=True)

    def finish_round(self, timed=False):
        st = self.state
        if timed:
            for idx in st["ids"][st["step"] :]:
                self.lib.score(self.deck.uid, self.deck.cards[idx], False, st["mode"])
                st["errors"].append([idx, "", ""])
        self.lib.save_session(self.deck.uid, None)
        self.page("Trening")
        total = len(st["ids"])
        panel1, b = panel("hero", 24)
        self.body.addWidget(panel1)
        b.addWidget(text("PODSUMOWANIE   /   " + st["mode"].upper(), "heroOver"))
        b.addWidget(
            text(f"{st['right']} / {total}     ·     {round(100 * st['right'] / total)}%", "heroTitle")
        )
        b.addWidget(
            text(
                "Koniec rundy. Odpowiedzi otwarte sprawdzaj również z kluczem."
                if st["errors"]
                else "Wszystko poprawnie. Wróć do tego zestawu w kolejnym terminie.",
                "heroSub",
            )
        )
        row = line(button("Wróć do zestawu", self.overview, "primary"), button("Postępy", self.stats), button("Nagraj z lektorem", self.listen_cards), None)
        if st["errors"]:
            row.insertWidget(0, button("Powtórz błędy", self.retry_errors))
        self.body.addLayout(row)
        if st["errors"]:
            self.error_page(0)
        self.body.addStretch()

    def retry_errors(self):
        st = self.state
        ids = list(dict.fromkeys(row[0] for row in st["errors"]))
        if st["mode"] == ed.MODES[5]:
            # Replay the same ordering tasks using their original seeds.
            mode = st["mode"]
            seeds = [st.get("seeds", {}).get(str(i), st["seed"] + st["ids"].index(i)) for i in ids]
        else:
            mode, seeds = ed.MODES[2], []
        self.state = dict(
            mode=mode,
            ids=ids,
            step=0,
            right=0,
            errors=[],
            lang=st["lang"],
            seed=random.randrange(2**30),
            seeds={str(i): s for i, s in zip(ids, seeds)},
            end=0,
        )
        self.lib.save_session(self.deck.uid, self.state)
        self.exercise()

    def error_page(self, index):
        rows = self.state["errors"]
        select = combo([f"Zadanie do poprawy   {n + 1} / {len(rows)}" for n in range(len(rows))])
        select.setCurrentIndex(index)
        p, b = panel()
        self.body.addWidget(p)
        b.addLayout(line(select, None))
        q, ans, correct, cite = text("", "subtitle"), text(""), text("", "solution"), text("", "sub")
        for w in (q, ans, correct, cite):
            b.addWidget(w)

        def draw(n):
            pos, v, solution = rows[n]
            c = self.deck.cards[pos]
            q.setText("Poprawna kolejność" if solution else c.q)
            ans.setText("Twoja odpowiedź  ·  " + (v or "Brak"))
            correct.setText("Klucz  ·  " + (solution or c.a))
            cite.setText(c.source + ("\n" + c.explanation if c.explanation else ""))

        draw(index)
        select.currentIndexChanged.connect(draw)
