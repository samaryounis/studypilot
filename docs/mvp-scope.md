‫‪StudyPilot — MVP Scope and Build Prompt‬‬
‫الـ ‪ Spec‬والـ ‪ Plan‬بتوعك للمشروع كله‪ .‬الـ ‪ MVP‬هو أصغر نسخة تشتغل وتفيدك فعاًل في مذاكرتك‪ ،‬وبعدها‬
                                                                                          ‫نزّود‪.‬‬


                                                              ‫‪ .1‬الفكرة الأساسية للـ ‪MVP‬‬
    ‫أنا (طالبة واحدة) أرفع ساليدز مادة واحدة‪ ،‬وأسأل الـ ‪ agent‬فيجاوب من الساليدز بس مع ذكر رقم‬
                             ‫الساليد‪ ،‬وبعدين يعملي كويز على اللي ذاكرته ويصححه ويديني سكور‪.‬‬

 ‫لو الحاجة دي اشتغلت كويس‪ ،‬باقي المشروع هيتبني فوقها‪ .‬ولو ما اشتغلتش كويس‪ ،‬مفيش ‪ feature‬تانية‬
                                                                              ‫هتنقذ المشروع‪.‬‬


                                                                                 ‫‪ .2‬جوه الـ ‪MVP‬‬
   ‫‪ plan‬زي ما الـ( في كل جدول ‪ user_id‬يفضل فيه ‪ schema‬بسيط بحساب واحد‪ ،‬مع إن الـ ‪Auth‬‬
   ‫‪.‬بعدين ما يبقاش إعادة بناء ‪ multi-user‬عشان الـ )عامله‬
   ‫‪.‬الموجود ‪ schema‬بنفس الـ )‪ (course‬مادة واحدة‬
   ‫وعمل ‪ chunks،‬استخراج النص بأرقام الصفحات والساليدز‪ ،‬وتقسيمه ‪PPTX:‬و ‪ PDF‬رفع‬
   ‫‪ pgvector.‬وتخزينها في ‪embeddings،‬‬
   ‫‪.‬محدد ‪ plan‬زي ما الـ ‪ RRF‬ودمجهم بـ ‪keyword‬و ‪Hybrid search: vector‬‬
   ‫ولو الإجابة مش في المواد‪). ،‬اسم الملف ‪ +‬رقم الساليد( ‪ citation‬كل إجابة ليها ‪Grounded Q&A:‬‬
   ‫‪ relevance gate).‬الـ( يقول كده بدل ما يخّمن ‪ agent‬الـ‬
   ‫‪.‬بسيط بأداة بحث واحدة ‪Chat panel‬‬
   ‫أو من ساليدات معينة‪ ،‬وتصحيح كل إجابة (صح أو صح جزئًيا أو غلط مع ‪ section‬توليد أسئلة من ‪Quiz:‬‬
   ‫‪ attempts.‬تفسير)‪ ،‬وسكور بيتحفظ في الـ‬
   ‫‪ citation verification.‬والـ ‪ grading‬والـ ‪ RRF‬الـ ‪ domain logic:‬للـ ‪Tests‬‬


                                                                    ‫‪ .3‬بّر ه الـ ‪( MVP‬بعدين)‬
                                                                              ‫ملخص جروب الدفعة‬
                                              ‫الـ ‪ Upcoming Events‬والـ ‪ tasks‬والـ ‪reminders‬‬
                                         ‫الـ ‪ Roadmap‬وحساب نسبة الإنجاز على الـ ‪dashboard‬‬
                       ‫​‪streaks‬و ‪flashcards‬و ‪study plan‬و ‪exam mode‬و ‪Spaced repetition‬‬
                                            ‫بروفايالت الزميالت وصالحيات الـ ‪ admin‬والـ ‪quotas‬‬
                                                              ‫االستضافة (أول ما تحبي تشاركيه)‬



                                                                                                  ‫‪1/3‬‬
                                                                                ‫ مراحل البناء‬.4
                                                       .‫كل مرحلة الزم تشتغل وتتجرب قبل اللي بعدها‬

 1. Phase 0, Skeleton: ‫ هيكل الـ‬repo، ‫ والـ‬config، ‫ والـ‬DB ‫ والـ‬migrations، ‫ والـ‬pytest، ‫وأول‬
    endpoint ‫ الـ‬:‫ معيار النجاح‬.‫ بسيط‬app ‫ يقوم والـ‬tests ‫تعّدي‬.
 2. Phase 1, Ingestion and Search: ‫ ← رفع ملف‬chunks ← embeddings ← :‫ معيار النجاح‬.‫بحث‬
    ‫أرفع ساليدات مادة وأدّور على مصطلح فيرّج ع الساليد الصح‬.
 3. Phase 2, Grounded Ask: ‫ إجابة مع‬citations ‫ والـ‬relevance gate. ‫ أسأل عن حاجة‬:‫معيار النجاح‬
    ‫ وأسأل عن حاجة مش فيها فيقول مش القيها‬،‫في الساليدز فتجي الإجابة مع الرقم الصح‬.
 4. Phase 3, Quiz and Grading: ‫ أخلص‬:‫ معيار النجاح‬.‫ توليد أسئلة وتصحيح وسكور‬section ‫فيطلعلي‬
    ‫كويز ويصححه‬.
 5. Phase 4, Minimal UI: ‫ أستخدمه بنفسي في مذاكرة‬:‫ معيار النجاح‬.‫ وصفحة كويز‬،‫ وشات‬،‫صفحة رفع‬
    ‫حقيقية‬.

                . ‫ نزّودها الأول حسب اللي حّس يتي إنك محتاجاه فعاًل‬feature ‫ نقرر سوا أنهي‬Phase 4 ‫بعد‬


5. Prompt ‫ للـ‬Claude Code (3 ‫)الخطوة‬
  Implementation ‫ والـ‬Technical Spec ‫ الـ‬:‫ وحطي فيه ملفين‬،‫ في فولدر فاضي‬Claude Code ‫افتحي‬
 ‫ بعدين الصقي النص‬.) docs/plan.md ‫ و‬docs/spec.md ‫ ومن الأفضل‬،Markdown ‫ (انسخيهم كـ‬Plan
                                                                                      :‫ده‬

 You are my senior engineer and mentor. I am a student building StudyPilot.
 Read docs/spec.md and docs/plan.md fully before doing anything.


 We are building ONLY the MVP, in phases. Do not build features outside the
 current phase.


 MVP scope: single user, one course; upload PDF/PPTX; chunk + embed with page
 or slide numbers; hybrid search (vector + keyword + RRF); grounded Q&A with
 citations and a "not in the materials" refusal; quiz generation, grading and
 score storage; a minimal chat UI.


 Out of scope for now: group summary, events/tasks, roadmap dashboard,
 spaced repetition, exam mode, study plan, flashcards, streaks, multi-user
 admin, hosting.


 Rules for how we work:
 1. Follow the architecture rules and file layout in docs/plan.md exactly
    (layers, dependency direction, naming). If you think the plan is wrong,



                                                                                                   2/3
   tell me and ask before deviating.
2. Before writing any class or function, explain in 2-3 simple sentences WHY
   it exists and why it belongs in that layer. I will ask follow-up
questions.
3. Work in small steps. After each step, run the tests and show me the
result.
   Write tests for pure logic (RRF, grading rules, citation verification).
4. Never hardcode secrets. Use environment variables and a .env.example.
5. Keep prompts in ai/prompts/*.md files, not inside functions.
6. Stop at the end of each phase and wait for me to confirm before starting
   the next one.


Start with Phase 0 (skeleton): first give me a short checklist of exactly
what you will create, then wait for my OK.




                                                                     ‫ إزاي تستخدميه صح‬.6
     ‫ ده الهدف الأساسي من‬.‫ مش فاهماها قبل ما تكّملي‬function ‫ أو‬class ‫اسألي "ليه" عن أي‬
                                                                            .‫الطريقة دي‬
،‫ ولو حّس يتي إن إجابة غلط أو بتهلوس‬،‫ بنفسك على ساليدات حقيقية من موادك‬phase ‫جّر بي كل‬
                                                       .‫قوليله ويصّلحها قبل المرحلة اللي بعدها‬
   .‫ وّقفيه واطلبي مثال‬،‫ لو ما فهمتيش حاجة‬.‫متسيبيش أي حاجة ماشية وانتي مش فاهماها‬
       .‫ عشان لو حاجة بوظت ترجعي لآخر نسخة شغالة‬،phase ‫ بعد كل‬git ‫احفظي شغلك في‬




                                                                                                 3/3
