package pt.utl.ist.elab.driver.condensadorcilindrico.translators;

import java.util.logging.Logger;
import pt.utl.ist.elab.driver.serial.stamp.AbstractStampDriver;
import pt.utl.ist.elab.driver.serial.stamp.transproc.AbstractStampTranslator;
import pt.utl.ist.elab.driver.serial.stamp.transproc.StampCommand;

public class StampConfigTranslator extends AbstractStampTranslator {
   public static final float SCALE_FACTOR_POSITIONS_TO_HARDWARE = 2.9385965F;
   public static final String COMMAND_IDENTIFIER;
   public static final String START_POS_STR = "StartPosition";
   public static final String END_POS_STR = "EndPosition";
   public static final String NUMSAMPLES_STR = "Numero de Amostras";
   private static final Logger LOGGER;

   public StampConfigTranslator() {
      super(COMMAND_IDENTIFIER);
   }

   public boolean translate(StampCommand command) {
      if (command.getCommandIdentifier() != null && command.getCommandIdentifier().equalsIgnoreCase(COMMAND_IDENTIFIER)) {
         int numPoints = (Integer)command.getCommandData("Numero de Amostras");
         float startPos = ((Integer)command.getCommandData("StartPosition")).floatValue();
         float endPos = ((Integer)command.getCommandData("EndPosition")).floatValue();
         startPos = 2.9385965F * startPos;
         endPos = 2.9385965F * endPos;
         int startPosInt = (int)startPos;
         int endPosInt = (int)endPos;
         String commandStr = command.getCommandIdentifier() + " " + startPosInt + " " + endPosInt + " " + numPoints;
         LOGGER.fine("sending the command: " + commandStr);
         command.setCommand(commandStr);
         return true;
      } else {
         return false;
      }
   }

   static {
      COMMAND_IDENTIFIER = AbstractStampDriver.CONFIG_OUT_STRING;
      LOGGER = Logger.getLogger(StampConfigTranslator.class.getName());
   }
}
