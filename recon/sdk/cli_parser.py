# =====================================================================================
# Imports External
# =====================================================================================
from argparse import ArgumentParser
# =====================================================================================
# CLI Parser Class
# =====================================================================================
class CLIParser(ArgumentParser):
    '''
    Module Command Line Parser
    '''

    # =====================================================================================
    # Functions
    # =====================================================================================
    def __init__(self, command):
        '''
        Constructor

        :param command: The base command that is being parsed
        :type command: str
        '''
        super(CLIParser, self).__init__(prog=command, exit_on_error=False)

    # =====================================================================================
    # Argparse Overrides
    # =====================================================================================
    def parse_args(self, args=None, namespace=None):
        '''Override: return None if help command is used'''
        if args is not None:
            for arg in args:
                if arg in ("-h", "--help"):
                    self.print_help()
                    return None
        return super().parse_args(args, namespace)

    def exit(self, status = 0, message = None):
        '''Override: Don't exit'''
        if status != 0:
            super(CLIParser, self).exit(status, message)
        return
