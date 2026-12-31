// Keep quiz content aligned with labs/course.py and links with docs/course.md.
// Each correct answer is a one-based choice number, as in the terminal course.
const LESSONS = [
  {
    "id": 1, "title": "Evaluate a meeting brief", "torch": false,
    "question": "A complete schedule has no feasible slot. What should a solver return?",
    "choices": ["An empty interval", "None", "A shorter slot"], "correct": 2,
    "explanation": "An explicit absence keeps infeasibility distinct from a zero-minute task.",
    "guide": "docs/first-lab.md", "source": "personal_agent/tools.py"
  },
  {
    "id": 2, "title": "One decision, one observation", "torch": false,
    "question": "A proposed call is denied. What does it consume?",
    "choices": ["One attempt", "A calendar read", "Nothing"], "correct": 1,
    "explanation": "A separate attempt budget stops loops even when a tool never executes.",
    "guide": "docs/second-lab.md", "source": "labs/lab2/loop.py"
  },
  {
    "id": 3, "title": "Sampling, reflection and verification", "torch": false,
    "question": "Independent draws succeed 60% of the time. What is the probability at least one of five works?",
    "choices": ["60%", "92.22%", "98.976%"], "correct": 3,
    "explanation": "All five fail with probability 0.4 to the fifth power. A selector still needs to find a success.",
    "guide": "docs/agent-labs.md#lab-3", "source": "labs/lessons/l03_sampling.py"
  },
  {
    "id": 4, "title": "Typed tools, timeouts and safe retries", "torch": false,
    "question": "A write times out after commit. What can prevent a duplicate?",
    "choices": ["A new request ID", "Reusing the original operation key", "Increasing temperature"], "correct": 2,
    "explanation": "A durable operation key lets the receiver recognize a retry across connections.",
    "guide": "docs/agent-labs.md#lab-4", "source": "labs/lessons/l04_authority.py"
  },
  {
    "id": 5, "title": "Memory, permissions and corrections", "torch": false,
    "question": "Which data path can leak a corrected deadline despite a fresh database lookup?",
    "choices": ["Old conversation context", "A new integer revision", "The clock"], "correct": 1,
    "explanation": "A previous assistant reply can reintroduce a superseded fact.",
    "guide": "docs/agent-labs.md#lab-5", "source": "labs/lessons/l05_memory.py"
  },
  {
    "id": 6, "title": "Retrieval, context budgets and citations", "torch": false,
    "question": "The right note is in the prompt but the answer uses a number from another split. What failed?",
    "choices": ["Source eligibility", "Indexing", "Claim grounding"], "correct": 3,
    "explanation": "Retrieval found the document. The reported value still needs support from the right row.",
    "guide": "docs/agent-labs.md#lab-6", "source": "labs/lessons/l06_retrieval.py"
  },
  {
    "id": 7, "title": "Planning, execution and replanning", "torch": false,
    "question": "A required table is missing. Which step is still valid?",
    "choices": ["Compare both scores", "Summarize the available evidence", "Invent the second table"], "correct": 2,
    "explanation": "A dependency graph identifies safe partial work when a prerequisite fails.",
    "guide": "docs/agent-labs.md#lab-7", "source": "labs/lessons/l07_planning.py"
  },
  {
    "id": 8, "title": "When to ask, retrieve or answer", "torch": false,
    "question": "Which unit should be resampled when several prompts belong to the same project?",
    "choices": ["Whole projects", "Individual tokens", "Successful prompts"], "correct": 1,
    "explanation": "Resampling projects preserves dependence within a project and the paired comparison.",
    "guide": "docs/agent-labs.md#lab-8", "source": "labs/lessons/l08_policy.py"
  },
  {
    "id": 9, "title": "Personalization and unreliable judges", "torch": false,
    "question": "Eight of ten rated turns were useful. Fifty turns ran. What share was rated?",
    "choices": ["80%", "16%", "20%"], "correct": 3,
    "explanation": "Rating coverage is 10/50. The usefulness of the other 40 turns is unknown.",
    "guide": "docs/agent-labs.md#lab-9", "source": "labs/lessons/l09_feedback.py"
  },
  {
    "id": 10, "title": "Tokenization, bigrams and loss", "torch": false,
    "question": "What happens to next-token loss when target probability halves?",
    "choices": ["It doubles", "It increases by log(2)", "It stays the same"], "correct": 2,
    "explanation": "Subtracting the two negative log probabilities leaves log(2) nats.",
    "guide": "docs/model-labs.md#lab-10", "source": "labs/lessons/l10_tokens.py"
  },
  {
    "id": 11, "title": "Build and train a causal decoder", "torch": true,
    "question": "Change the final input token. Which logits may change with a causal mask in evaluation mode?",
    "choices": ["Only the final position", "Every position", "Only the first position"], "correct": 1,
    "explanation": "Earlier queries cannot attend to later keys.",
    "guide": "docs/model-labs.md#lab-11", "source": "labs/lessons/l11_decoder.py"
  },
  {
    "id": 12, "title": "Cache, decoding and latency", "torch": true,
    "question": "Which quantity grows linearly with cached sequence length in a full KV cache?",
    "choices": ["Parameter count", "Vocabulary size", "Cached bytes"], "correct": 3,
    "explanation": "Each cached position adds a key and a value per layer and KV head.",
    "guide": "docs/model-labs.md#lab-12", "source": "labs/lessons/l12_inference.py"
  },
  {
    "id": 13, "title": "Supervised learning with LoRA", "torch": true,
    "question": "What changes in a low-rank adapter update?",
    "choices": ["All base weights", "Two small factor matrices", "The target labels"], "correct": 2,
    "explanation": "A frozen base receives an additive low-rank update. The loss still comes from supervised labels.",
    "guide": "docs/model-labs.md#lab-13", "source": "labs/lessons/l13_adaptation.py"
  },
  {
    "id": 14, "title": "Preferences, rewards and policy updates", "torch": true,
    "question": "All sampled actions get identical rewards. What survives group mean subtraction?",
    "choices": ["Zero relative signal", "A positive signal for all", "Only the first action"], "correct": 1,
    "explanation": "Every reward equals the group mean. Guard the normalization against zero variance.",
    "guide": "docs/model-labs.md#lab-14", "source": "labs/lessons/l14_preferences.py"
  },
  {
    "id": 15, "title": "Positions, expert routing and data scaling", "torch": true,
    "question": "If all tokens choose one expert, what is most directly harmed?",
    "choices": ["Vocabulary size", "Causality", "Load balance"], "correct": 3,
    "explanation": "Sparse computation is efficient only when the workload fits the available capacity.",
    "guide": "docs/model-labs.md#lab-15", "source": "labs/lessons/l15_architecture.py"
  },
  {
    "id": 16, "title": "Training systems and memory accounting", "torch": true,
    "question": "Two equal microbatches use mean losses. How should their gradients be combined?",
    "choices": ["Sum unscaled", "Average", "Keep the largest"], "correct": 2,
    "explanation": "Each microbatch mean needs weight one half for the same full-batch objective.",
    "guide": "docs/model-labs.md#lab-16", "source": "labs/lessons/l16_training.py"
  },
  {
    "id": 17, "title": "Serving, batching and speculative decoding", "torch": true,
    "question": "When is a cached prefix safe to reuse here?",
    "choices": ["Same context and authorization scope", "Same first word", "Same model alone"], "correct": 1,
    "explanation": "Scope, model, revision and exact token prefix are part of the cache identity.",
    "guide": "docs/model-labs.md#lab-17", "source": "labs/lessons/l17_serving.py"
  },
  {
    "id": 18, "title": "Parallel tools and agent collaboration", "torch": false,
    "question": "Two workers agree using one shared erroneous table. How many independent sources are there?",
    "choices": ["Two", "One", "Three"], "correct": 2,
    "explanation": "Count distinct evidence and its provenance separately from worker count.",
    "guide": "docs/systems-labs.md#lab-18", "source": "labs/lessons/l18_teams.py"
  },
  {
    "id": 19, "title": "Read a table from pixels", "torch": false,
    "question": "An extracted value is correct but the unit is wrong. What should a claim-level grader do?",
    "choices": ["Accept the digits", "Ignore the unit", "Fail the claim"], "correct": 3,
    "explanation": "Value, units, row, page and source are part of the same evidence contract.",
    "guide": "docs/systems-labs.md#lab-19", "source": "labs/lessons/l19_vision.py"
  },
  {
    "id": 20, "title": "Deployment, cancellation and recovery", "torch": false,
    "question": "After an interrupted turn, what should a fresh process observe?",
    "choices": ["A committed pair or no change", "A partial plan", "A duplicated turn"], "correct": 1,
    "explanation": "An answer and staged state belong in the same transaction.",
    "guide": "docs/systems-labs.md#lab-20", "source": "labs/lessons/l20_deployment.py"
  },
  {
    "id": 21, "title": "Ship a reproducible agent report", "torch": false,
    "question": "What should happen after tuning on a failing evaluation prompt?",
    "choices": ["Count it as fresh", "Keep it for regression and reserve new cases", "Delete it"], "correct": 2,
    "explanation": "Tuning changes the role of a case. Keep the original result and freeze another set.",
    "guide": "docs/systems-labs.md#lab-21", "source": "labs/lessons/l21_capstone.py"
  }
];
