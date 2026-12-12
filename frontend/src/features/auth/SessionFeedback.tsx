import { Button } from '../../components/ui/Button'
import { ErrorState, LoadingIndicator } from '../../components/ui/Feedback'
import { Card } from '../../components/ui/Surfaces'
import { useSession } from './session-context'

export function SessionFeedback() {
  const { state, signOut, retry } = useSession()

  if (state.status === 'loading' || state.status === 'signing-out') {
    return (
      <Card className="auth-panel">
        <LoadingIndicator label={state.status === 'loading' ? 'Checking session' : 'Signing out'} />
      </Card>
    )
  }

  if (state.status === 'unavailable') {
    return (
      <ErrorState title="Session unavailable" description="The authentication service could not be reached."
        action={<Button onClick={retry}>Retry</Button>} />
    )
  }

  if (state.status === 'logout-failed') {
    return (
      <ErrorState title="Logout could not be confirmed" description="Your workspace is closed. Retry to end the session on the server."
        action={<Button onClick={() => void signOut()}>Retry logout</Button>} />
    )
  }

  return null
}
