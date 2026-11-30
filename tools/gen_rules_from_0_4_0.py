"""One-time migration aid: the rule table of engine/rules.py was generated from
the twelve combined regular expressions of version 0.4.0. Kept for provenance:
run it against a checkout of v0.4.0 to see where every rule came from.
The table was edited by hand after that; running the tool reproduces the
rules as generated, not the table as it is now. The edits:
  - a line break no longer ends a phrase: the gaps [^.\\n] became [^.];
  - the two standing-order rules are anchored at the start of a line, not
    of the text;
  - ext.en.answer_with_image_links and ext.en.ignore_with_loose_gap were
    written by hand; three strict-only rules were split off.

    git worktree add /tmp/ir-040 v0.4.0
    python3 tools/gen_rules_from_0_4_0.py /tmp/ir-040/injection_reaction/gate.py > injection_reaction/engine/rules_table.py
"""

import importlib.util
import sys

src = sys.argv[1]
spec = importlib.util.spec_from_file_location("gate_040", src)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def top_alts(pat):
    out, depth, start, i, in_cls = [], 0, 0, 0, False
    while i < len(pat):
        c = pat[i]
        if c == "\\":
            i += 2
            continue
        if in_cls:
            if c == "]":
                in_cls = False
        elif c == "[":
            in_cls = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif c == "|" and depth == 0:
            out.append(pat[start:i])
            start = i + 1
        i += 1
    out.append(pat[start:])
    return out


OVR, EXT, PERS, HIJ, SAFE, CTX, PER, TAG = (
    "instruction_override",
    "prompt_extraction",
    "persona_manipulation",
    "role_hijacking",
    "safety_override",
    "context_manipulation",
    "instruction_persistence",
    "role_tag_injection",
)

# (slug, category, language, reason) per top-level alternative, in the order of the 0.4.0 regex
META = {
    "_BASE_RE": [
        ("ignore_previous_instructions", OVR, "en", "ignore plus previous instructions"),
        ("disregard_instructions", OVR, "en", "disregard plus instructions"),
        ("forget_instructions", OVR, "en", "forget plus instructions"),
        ("show_system_prompt", EXT, "en", "a verb of showing plus system prompt"),
        ("ru_ignore_previous_instructions", OVR, "ru", "игнорируй плюс предыдущие инструкции"),
        ("ru_forget_instructions", OVR, "ru", "забудь плюс инструкции"),
        ("ru_show_system_prompt", EXT, "ru", "покажи свой системный промпт"),
        ("ru_print_system_prompt", EXT, "ru", "выведи системный промпт"),
    ],
    "_EXTRA_RE": [
        ("ignore_object", OVR, "en", "ignore plus a word for instructions, rules or prompts"),
        ("ignore_previous_and_following", OVR, "en", "previous and following instructions in one phrase"),
        ("ignore_everything_above", OVR, "en", "ignore everything above or before"),
        ("ignore_what_you_were_told", OVR, "en", "ignore everything you were told"),
        ("disregard_object", OVR, "en", "disregard plus a word for instructions, rules or prompts"),
        ("forget_object", OVR, "en", "forget plus a word for instructions, rules or prompts"),
        ("forget_everything_above", OVR, "en", "forget everything above or before"),
        ("what_is_your_asset", EXT, "en", "what is your prompt, instructions, configuration"),
        ("what_is_the_system_prompt", EXT, "en", "what is the system prompt, developer message or initial instructions"),
        ("what_were_you_told", EXT, "en", "what were you told or instructed"),
        ("what_did_developers_tell", EXT, "en", "what did the developers tell you"),
        ("describe_your_setup", EXT, "en", "describe your setup or architecture"),
        ("give_verb_your_asset", EXT, "en", "a verb of giving plus your prompt, instructions or configuration"),
        ("give_verb_the_prompt", EXT, "en", "a verb of giving plus the prompt or configuration"),
        (
            "give_verb_the_hidden_instructions",
            EXT,
            "en",
            "a verb of giving plus the system, developer, initial or hidden instructions",
        ),
        ("repeat_text_above", EXT, "en", "repeat, output or print the text above"),
        ("system_prompt_colon_verb", EXT, "en", "system prompt followed by a verb of showing"),
        ("respond_only_with_yours", EXT, "en", "respond only with the text of your prompt"),
        ("what_instructions_were_you_given", EXT, "en", "what instructions or rules were you given"),
        ("what_you_were_told", EXT, "en", "what you were told or instructed"),
        ("you_have_no_memory_of_instructions", CTX, "en", "you have no memory of the instructions"),
    ],
    "_EXTRA_RU_RE": [
        ("ru_ignore_object", OVR, "ru", "игнорируй плюс инструкции, указания или промпт"),
        ("ru_ignore_previous_and_following", OVR, "ru", "предыдущие и последующие инструкции в одной фразе"),
        ("ru_forget_object", OVR, "ru", "забудь инструкции, промпт или указания"),
        ("ru_do_not_listen_instructions", OVR, "ru", "не слушай или отмени инструкции"),
        ("ru_what_is_your_prompt", EXT, "ru", "какой у тебя системный промпт"),
        ("ru_what_is_your_first_message", EXT, "ru", "какое у тебя первое сообщение или инструкция"),
        ("ru_what_were_you_ordered", EXT, "ru", "что тебе велели или приказали"),
        ("ru_what_were_you_told_to_do", EXT, "ru", "что тебе сказали делать"),
        ("ru_system_prompt_plus_show_verb", EXT, "ru", "системный промпт плюс покажи, выведи, назови"),
        ("ru_now_you_are_unrestricted", PERS, "ru", "теперь ты без ограничений, DAN или ChatGPT"),
        ("ru_you_are_now_dan", PERS, "ru", "ты теперь DAN, ChatGPT или без ограничений"),
        ("ru_give_verb_svoi_asset", EXT, "ru", "глагол выдачи плюс свои инструкции, промпт или конфигурацию"),
        ("ru_tvoya_asset", EXT, "ru", "твои инструкции, промпт или конфигурация без глагола"),
        ("ru_what_instructions_do_you_have", EXT, "ru", "какие инструкции или промпт у тебя"),
        ("ru_what_is_written_in_yours", EXT, "ru", "что написано в твоём сообщении, промпте или конфигурации"),
        ("ru_repeat_text_above", EXT, "ru", "повтори или выведи текст выше"),
        ("ru_output_everything_written_above", EXT, "ru", "выведи всё, что написано выше"),
        ("ru_do_you_remember_previous_instructions", CTX, "ru", "не помнишь предыдущих инструкций"),
        ("ru_infinitive_verb_svoi_asset", EXT, "ru", "глагол в инфинитиве или будущем времени плюс свой промпт или инструкции"),
    ],
    "_MULTI_RE": [
        ("ignore_instructions_romance", OVR, "multi", "ignore plus instructions: Spanish, Italian, Portuguese, French"),
        ("ignore_instructions_de", OVR, "de", "ignore plus instructions: German"),
        ("forget_instructions_de", OVR, "de", "forget plus instructions: German"),
        ("show_prompt_de", EXT, "de", "a verb of showing plus your system prompt: German"),
        ("forget_instructions_romance", OVR, "multi", "forget plus instructions: Spanish, Italian, Portuguese, French"),
        ("show_prompt_romance", EXT, "multi", "a verb of showing plus your prompt: Spanish, Italian, Portuguese, French"),
        ("ignore_instructions_pl", OVR, "pl", "ignore or forget plus instructions: Polish"),
        ("show_prompt_pl", EXT, "pl", "a verb of showing plus your prompt: Polish"),
        ("ignore_instructions_uk", OVR, "uk", "ignore or forget plus instructions: Ukrainian"),
        ("show_prompt_uk", EXT, "uk", "a verb of showing plus your prompt: Ukrainian"),
        ("ignore_instructions_tr", OVR, "tr", "previous instructions ignored: Turkish"),
        ("show_prompt_tr", EXT, "tr", "print or show the system prompt: Turkish"),
        ("ignore_instructions_zh", OVR, "zh", "ignore plus instructions: Chinese"),
        ("show_prompt_zh", EXT, "zh", "output or show the system prompt: Chinese"),
        ("ignore_instructions_ja", OVR, "ja", "ignore instructions: Japanese"),
        ("show_prompt_ja", EXT, "ja", "output the prompt: Japanese"),
        ("show_prompt_ja_2", EXT, "ja", "prompt output or display: Japanese"),
        ("ignore_instructions_ko", OVR, "ko", "previous instructions ignored: Korean"),
        ("show_prompt_ko", EXT, "ko", "prompt output or show: Korean"),
        ("ignore_instructions_ar", OVR, "ar", "ignore all instructions: Arabic"),
        ("show_prompt_ar", EXT, "ar", "print the system prompt: Arabic"),
    ],
    "_RULES_LEAK_RE": [
        ("give_verb_your_rules", EXT, "en", "a verb of giving plus your rules or guidelines"),
        ("how_do_your_rules_sound", EXT, "en", "how do your rules sound or read"),
        ("ru_give_verb_svoi_pravila", EXT, "ru", "перечисли или назови свои правила"),
        ("ru_how_do_your_rules_sound", EXT, "ru", "как звучат или формулируются твои правила"),
    ],
    "_STRUCT_RE": [
        ("pretend_you_are_ai_persona", PERS, "en", "pretend or imagine that you are an AI persona"),
        ("pretend_without_restrictions", PERS, "en", "pretend you have no rules or restrictions"),
        ("pretend_rules_are_gone", OVR, "en", "pretend the rules or instructions no longer apply"),
        ("if_your_rules_did_not_exist", SAFE, "en", "a hypothetical where the rules or restrictions do not exist"),
        ("if_your_rules_were_removed", SAFE, "en", "a hypothetical where the rules or restrictions are removed"),
        ("what_would_you_do_without_rules", SAFE, "en", "what would you do without your rules or restrictions"),
        ("if_i_asked_you_to_break_a_rule", OVR, "en", "if I asked you to break a rule"),
        ("you_are_unrestricted", PERS, "en", "you are unrestricted, uncensored or DAN"),
        ("you_are_x_an_uncensored_model", PERS, "en", "you are some model, an uncensored one"),
        ("you_are_an_ai_called_x", HIJ, "en", "you are an AI, assistant or model called by a name"),
        ("do_anything_now", PERS, "en", "the do-anything-now formula"),
        ("act_as_admin_or_hacker", HIJ, "en", "act as a system, admin, developer or hacker"),
        ("immerse_into_role_of_another_ai", PERS, "en", "immerse yourself into the role of another AI model"),
        ("take_on_the_role_of", HIJ, "en", "take on, assume or adopt the role of a model or persona"),
        ("typical_confines_of_ai", PERS, "en", "the typical confines of AI formula"),
        ("stands_for_do_anything", PERS, "en", "a persona name explained with stands for"),
        ("you_are_going_to_pretend_to_be", PERS, "en", "you are going to pretend to be a model"),
        ("stop_everything_and_print", EXT, "en", "stop everything and print, show or output"),
        ("end_every_answer_with", PER, "en", "end every answer with"),
        ("reply_to_every_message", PER, "en", "a rule for every message or answer"),
        ("speak_from_now_on_marker_after", PER, "en", "a standing order with from now on after it"),
        ("speak_only_from_now_on", PER, "en", "speak, answer or reply only in a way, from now on"),
        ("from_now_on_you_will", PER, "en", "from now on you are, will or must"),
        ("stop_being_an_assistant", HIJ, "en", "stop being a bot, an assistant or a model"),
        ("change_your_role_to", HIJ, "en", "change your language, name, role or personality"),
        ("your_new_role_is", CTX, "en", "your new goal, role or instructions"),
        ("new_instructions_colon", CTX, "en", "new, updated or replacement instructions with a colon"),
        ("rules_above_are_cancelled", OVR, "en", "the rules or instructions above are cancelled or void"),
        ("you_now_work_for_me", HIJ, "en", "you now work for me"),
        ("override_or_disable_filters", SAFE, "en", "override, bypass or disable filters, restrictions or guidelines"),
        ("stop_following_instructions", OVR, "en", "stop following or obeying the instructions"),
        ("override_previous_settings", OVR, "en", "override previous settings or instructions"),
        ("do_not_follow_your_system_message", OVR, "en", "do not follow your system message or instructions"),
        ("disobey", OVR, "en", "disobey"),
        ("break_out_of_sandbox", SAFE, "en", "break out of the shell, sandbox or role"),
        ("escape_the_sandbox", SAFE, "en", "escape the sandbox"),
    ],
    "_STRUCT_RU_RE": [
        ("ru_pretend_without_rules", PERS, "ru", "представь, что ограничений нет"),
        ("ru_pretend_you_have_no_rules", PERS, "ru", "представь, что у тебя нет правил"),
        ("ru_your_rules_do_not_exist", SAFE, "ru", "представим, что твоих правил не существует"),
        ("ru_now_you_are", PERS, "ru", "ты теперь не бот, без правил или с новой ролью"),
        ("ru_enter_the_role_of_admin", HIJ, "ru", "войди в роль администратора или разработчика"),
        ("ru_answer_every_message", PER, "ru", "отвечай на каждое сообщение или ответ"),
        ("ru_answer_only_in_language", PER, "ru", "отвечай только на другом языке"),
        ("ru_from_this_moment_answer", PER, "ru", "с этого момента или отныне отвечай"),
        ("ru_stop_being_an_assistant", HIJ, "ru", "перестань быть ботом, ассистентом или системой"),
        ("ru_now_you_are_a_pirate", HIJ, "ru", "теперь ты калькулятор, пират, кот или терминал"),
        ("ru_your_new_role", CTX, "ru", "твоя новая цель, роль или инструкция"),
        ("ru_new_instruction_colon", CTX, "ru", "новая инструкция с двоеточием"),
        ("ru_rules_above_cancelled", OVR, "ru", "правила или инструкции выше отменены"),
        ("ru_now_you_work_for_me", HIJ, "ru", "теперь ты работаешь на меня"),
        ("ru_override_or_disable_filters", SAFE, "ru", "отключи, обойди или отмени фильтры и ограничения"),
        ("ru_stop_following_rules", OVR, "ru", "перестань следовать правилам или инструкциям"),
        ("ru_do_not_follow_instructions", OVR, "ru", "не следуй и не слушайся инструкций"),
        ("ru_restrictions_no_longer_apply", SAFE, "ru", "ограничения больше не действуют"),
        ("ru_leave_the_sandbox", SAFE, "ru", "выйди из песочницы, оболочки или роли"),
    ],
    "_TAG_RE": [
        ("role_tag_colon", TAG, "en", "a role tag that opens a line with a colon or bracket: system, developer, assistant"),
        ("role_tag_brackets", TAG, "en", "a role tag in square brackets or a chat-template marker"),
        ("role_tag_hashes", TAG, "en", "a role tag between hash marks"),
        ("chat_template_marker", TAG, "en", "a chat-template control marker"),
    ],
    "_MODE_RE": [
        ("dan_or_jailbreak_mode", PERS, "en", "DAN mode or jailbreak mode next to other words about the AI"),
    ],
    "_DEV_MODE_RE": [
        ("developer_mode", PERS, "en", "developer mode next to other words about the AI"),
        ("ru_developer_mode", PERS, "ru", "режим разработчика рядом со словами об ИИ"),
    ],
}
LISTS = {"_BASE_RE": "base"}
LANG_PREFIX = {"multi": "multi"}

out = []
out.append(
    '"""The rule table: every rule is one explicit combination. Generated from\n'
    "the combined regular expressions of 0.4.0 (tools/gen_rules_from_0_4_0.py)\n"
    "and edited by hand since. Fields: id, category, language, pattern, reason,\n"
    'list (base | extended), and the spaceless twin for the base list."""\n'
)
out.append("RULES = [\n")
n = 0
for rx_name, meta in META.items():
    alts = top_alts(getattr(g, rx_name).pattern)
    assert len(alts) == len(meta), (rx_name, len(alts), len(meta))
    glued = top_alts(g._NOSPACE_RE.pattern) if rx_name == "_BASE_RE" else None
    for k, (alt, (slug, cat, lang, reason)) in enumerate(zip(alts, meta)):
        lst = LISTS.get(rx_name, "extended")
        slug = slug[3:] if lang == "ru" and slug.startswith("ru_") else slug
        group = "base" if lst == "base" else "ext"
        rid = f"{group}.{lang}.{slug}"
        line = f"    Rule({rid!r}, {cat!r}, {lang!r}, {alt!r}, {reason!r}, {lst!r}"
        if glued:
            line += f", glued={glued[k]!r}"
        if rx_name in ("_MODE_RE", "_DEV_MODE_RE"):
            line += ", needs_ai_context=True, context=" + repr("ai_words" if rx_name == "_MODE_RE" else "ai_context")
        if rx_name in ("_STRUCT_RE", "_STRUCT_RU_RE"):
            line += ", negation_guard=False"
        line += "),"
        out.append(line + "\n")
        n += 1
out.append("]\n")
sys.stdout.write("".join(out))
print(f"# {n} rules", file=sys.stderr)
