"""Apply the eight ROMANCER fixes (report ch. 7.2, appendix D.1) to a copy of RAND ROMANCER, commit 8c939e2.

Usage:  python apply_fixes.py <path-to-ROMANCER-copy>

Each fix is an exact text replacement. The script stops if a target text is not found,
so it never edits a different version of the code by mistake. The same changes are in
romancer_fixes.patch (use `git apply romancer_fixes.patch` instead, if you prefer).
"""
import pathlib
import sys

FIXES = [
    # (defect, file, old text, new text)
    ('1 import path', 'romancer/romancer/environment/environment.py',
     'from romancer.romancer.supervisor.supervisor import Supervisor',
     'from romancer.supervisor.supervisor import Supervisor'),

    ('2 action tuple', 'romancer/romancer/agent/escalationladderreasoner.py',
     '            self.environment.supervisor.deliver_messages(messages)\n',
     '            self.environment.supervisor.deliver_messages(list(messages))\n'),

    ('5 perception translation (submessage)', 'demo/hotline/hotline_percept.py',
     """            if hasattr(submessage, 'class_obj'):
                c = submessage.class_obj # fetch submessage's class constructor
""",
     """            if hasattr(submessage, '_fields') and len(submessage) >= 3:
                c = type(submessage) # DeterrentThreat, CompellentThreat, or ConcessionOffer
"""),
    ('5 perception translation (keep remaining fields)', 'demo/hotline/hotline_percept.py',
     """                l.append(submessage[2]) # append deadline or None
                return c(*l) # construct new DeterrentThreat, CompellentThreat, or ConcessionOffer using substitutions
""",
     """                l.extend(submessage[2:]) # keep deadline and the remaining fields
                return c(*l) # construct new DeterrentThreat, CompellentThreat, or ConcessionOffer using substitutions
            return submessage
"""),
    ('5 perception translation (call restored)', 'demo/hotline/hotline_percept.py',
     """            for message in percept.messages:
                edited_messages.append(message)
""",
     """            for message in percept.messages:
                if isinstance(message, PrivateMessage):
                    edited_messages.append(PrivateMessage(contents=digest_submessage(message.contents), recipient=message.recipient))
                else:
                    edited_messages.append(PublicMessage(contents=digest_submessage(message.contents)))
"""),

    ('6 CBR Peace (keep next rung on the ladder)', 'casebasedreasoner/casebasedreasoner/escalationladderreasoner.py',
     """            output += f"New and old scenarios not distant at all (distance={distance}), copying outcome: "
""",
     """            output += f"New and old scenarios not distant at all (distance={distance}), copying outcome: "
        top = len(self.parent_elr.escalation_ladder) - 1 if self.parent_elr is not None else None
        next_rung = max(0, next_rung if top is None else min(top, next_rung))
"""),
    ('6 CBR Peace (rung 0 is a value)', 'casebasedreasoner/casebasedreasoner/escalationladderreasoner.py',
     """        if next_rung:
            slots['next_rung'] = next_rung""",
     """        if next_rung is not None:
            slots['next_rung'] = next_rung"""),
    ('6 CBR Peace (filler 0 is a value)', 'casebasedreasoner/casebasedreasoner/mop.py',
     """                    if new_filler:
                        self.add_role_filler(role, new_filler)""",
     """                    if new_filler is not None:
                        self.add_role_filler(role, new_filler)"""),

    ('8 deterrent threat deadline (partial)', 'demo/hotline/hotline_rules.py',
     '                    if reasoner.time <= self.deadline:',
     '                    if reasoner.time <= dt.deadline:'),

    ('9 resolve estimate', 'demo/hotline/hotline_reasoner.py',
     '        self._fulfilled_threats += num_fulfilled_threats\n',
     '        self._fulfilled_threats = num_fulfilled_threats\n'
     '        self._unfulfilled_expired_threats = len(expired_threats)\n'),

    ('10 public message with deadline', 'demo/hotline/hotline_percept.py',
     """            c = self.submessage.class_of
            new_submessage = c(self.submessage[0], self.submessage[1], self.submessage[2] + time)
""",
     """            new_submessage = self.submessage._replace(deadline=self.submessage.deadline + time)
"""),
    ('10 private message stays private', 'demo/hotline/hotline_percept.py',
     """        deadline_time = 0 if self.submessage[2] is None else self.submessage[2]
        return HotlinePublicROMANCERMessage(uid, recipient, sender, 'HotlinePublicROMANCERMessage', time + deadline_time, self.submessage)
""",
     """        submessage = self.submessage
        if submessage.deadline is not None:
            submessage = submessage._replace(deadline=submessage.deadline + time)
        return HotlinePrivateROMANCERMessage(uid, recipient, sender, 'HotlinePrivateROMANCERMessage', time, submessage, target_uid=new_addressee)
"""),
    ('10 public recipients', 'demo/hotline/hotline_percept.py',
     "other_recipients = {agent.uid for agent in self.environment.agents} | private_recipients",
     "other_recipients = {agent.uid for agent in self.environment.agents} - private_recipients"),
    ('10 private recipient', 'demo/hotline/hotline_actions.py',
     """            recipient = 0
            private_message = PrivateMessage(contents=(self.message.submessage), recipient=recipient)
            supervisor.environment.perception_engine.force_message_percept(self.time, private_messages=[private_message], public_messages=[])
""",
     """            # two-party hotline: a private message goes to every agent except the sender
            private_messages = [PrivateMessage(contents=(self.message.submessage), recipient=a.uid)
                                for a in supervisor.environment.agents if a.uid != self.sender]
            supervisor.environment.perception_engine.force_message_percept(self.time, private_messages=private_messages, public_messages=[])
"""),

    ('11 re-deliberation time', 'demo/hotline/hotline_reasoner.py',
     '        next_redeliberate_time = self.environment.time + max(redeliberate_time, self.idle_time)',
     '        next_redeliberate_time = max(redeliberate_time, self.environment.time + self.idle_time)'),
]


def main(root):
    root = pathlib.Path(root)
    for defect, rel, old, new in FIXES:
        path = root / rel
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            if text.count(new) >= 1:
                print(f'[skip] defect {defect}: already applied ({rel})')
                continue
            sys.exit(f'[stop] defect {defect}: target text not found once in {rel}')
        path.write_text(text.replace(old, new), encoding='utf-8')
        print(f'[ok]   defect {defect}: {rel}')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
